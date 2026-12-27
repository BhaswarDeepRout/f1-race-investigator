/** Points and standings of a season. The same code runs on the page and in the check against the FIA's documents (scripts/97_check_standings.mjs). */
export type SeasonRace = { round: number; event: string; name: string; date: string; laps: number; planned: number; cars: [string, string, number | string][]; sprint: [string, string, number | string][]; fastest: string | null; circuit?: string | null };
export type SeasonFile = {
  year: number; drivers: Record<string, { code: string; name: string }>; teams: Record<string, string>; races: SeasonRace[];
  taken: { team: string; points: number; from: number; why: string }[]; excluded: { team: string; from: number; why: string }[];
};
export const TABLES = {
  real: [25, 18, 15, 12, 10, 8, 6, 4, 2, 1],
  2003: [10, 8, 6, 5, 4, 3, 2, 1],
  1991: [10, 6, 4, 3, 2, 1],
  wins: [] as number[],
} as const;
export type Table = keyof typeof TABLES;
export type Rules = { table: Table; sprints: boolean; fastest: boolean };
/** Did this season have sprints, or a point for the fastest lap? */
export const hadSprints = (year: number) => year >= 2021;
export const hadFastest = (year: number) => year >= 2019 && year <= 2024;
export const realRules = (year: number): Rules => ({ table: "real", sprints: hadSprints(year), fastest: hadFastest(year) });
export const isReal = (r: Rules, year: number) => { const q = realRules(year); return r.table === q.table && r.sprints === q.sprints && r.fastest === q.fastest; };

/** Another points table. The older tables knew no sprints and no point for the fastest lap, so both are left out until someone asks for them. */
export const withTable = (r: Rules, table: Table, year: number): Rules => (table === "real" ? realRules(year) : r.table === "real" ? { table, sprints: false, fastest: false } : { ...r, table });

const SHORT: [number, number[]][] = [[0.25, [6, 4, 3, 2, 1]], [0.5, [13, 10, 8, 6, 5, 4, 3, 2, 1]], [0.75, [19, 14, 12, 10, 8, 6, 4, 3, 2, 1]]];
/** Points for the first places of a race. A short race gave half points up to 2021. Since 2022 there is a table for the distance, in 2022 only if the race was not restarted, which never happened. */
export function racePoints(r: SeasonRace, year: number, table: Table): number[] {
  const full = [...TABLES[table]], done = r.laps / r.planned;
  if (done >= 0.75) return full;
  if (table !== "real" || year <= 2021) return full.map((p) => p / 2);
  return year === 2022 ? full : SHORT.find(([most]) => done < most)![1];
}
export const sprintPoints = (year: number): number[] => (year === 2021 ? [3, 2, 1] : [8, 7, 6, 5, 4, 3, 2, 1]);
/** The point for the fastest lap: only in the first ten, and since 2022 only after half the distance. */
export function fastestPoint(r: SeasonRace, year: number): string | null {
  const car = r.cars.find((c) => c[0] === r.fastest);
  return car && typeof car[2] === "number" && car[2] <= 10 && r.laps / r.planned >= (year >= 2022 ? 0.5 : 0) ? car[0] : null;
}

export type Row = { id: string; points: number; places: number[]; place: number };
/** The standings after a race, best first. `places[0]` counts wins, `places[1]` second places, and so on, in Grands Prix only. */
export function standings(s: SeasonFile, rules: Rules, of: "drivers" | "teams", after = s.races.length): Row[] {
  const k = of === "drivers" ? 0 : 1, all = new Map<string, Row>();
  const row = (id: string) => all.get(id) ?? (all.set(id, { id, points: 0, places: Array(20).fill(0), place: 0 }), all.get(id)!);
  for (const r of s.races.slice(0, after)) {
    const points = racePoints(r, s.year, rules.table), extra = rules.fastest ? fastestPoint(r, s.year) : null, sprint = sprintPoints(s.year);
    for (const c of r.cars) {
      const x = row(c[k]);
      if (typeof c[2] === "number") { x.points += points[c[2] - 1] ?? 0; x.places[c[2] - 1]++; }
      if (c[0] === extra) x.points += 1;
    }
    if (rules.sprints) for (const c of r.sprint) if (typeof c[2] === "number") row(c[k]).points += sprint[c[2] - 1] ?? 0;
  }
  if (of === "teams") {
    for (const t of s.excluded) if (after >= t.from) all.delete(t.team);
    for (const t of s.taken) if (after >= t.from) row(t.team).points -= t.points;
  }
  const sorted = [...all.values()].sort((a, b) => (rules.table === "wins" ? 0 : b.points - a.points) || compare(a, b) || b.points - a.points);
  sorted.forEach((x, i) => { const up = sorted[i - 1]; x.place = up && up.points === x.points && compare(up, x) === 0 ? up.place : i + 1; });
  return sorted;
}
const compare = (a: Row, b: Row) => { for (let i = 0; i < 20; i++) if (a.places[i] !== b.places[i]) return b.places[i] - a.places[i]; return 0; };
