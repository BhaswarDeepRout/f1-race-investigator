/** The words of driver or car, the rain switch point, the season what-if and the race report. */
import type { Sentence } from "./ask";
import { list, ordinal } from "./say";
import { fastestPoint, hadSprints, isReal, realRules, standings, TABLES, type Row, type Rules, type SeasonFile } from "./standings";

type Name = (code: string) => string;
const pc = (v: number) => `${Math.abs(v).toFixed(2)}%`;
const way = (v: number) => (v < 0 ? "quicker" : "slower");
/** A range in words. Both ends on one side need the word only once. */
export const span = (lo: number, hi: number) => (lo * hi > 0 ? `${pc(Math.abs(lo) < Math.abs(hi) ? lo : hi)} to ${pc(Math.abs(lo) < Math.abs(hi) ? hi : lo)} ${way(lo)}` : `${pc(lo)} quicker to ${pc(hi)} slower`);

// --- Driver or car ---
export type Part = [number, number, number];
/** `apart` is true when the range of the driver's part leaves out the usual driver. */
export type Split = { code: string; team: string; races: number; driver: Part | null; car: Part | null; day: number | null; apart: boolean };
export type DriverCar = { dry: boolean; least: number; checked: [number, number]; links: { pairs: number; changed: number; drivers: number; races: number }; slowed: boolean; without_monaco: number | null; drivers: Split[] };
export const linksSay = (d: DriverCar) => `In the ${d.links.races} qualifyings before this race that our source has official times for, ${d.links.pairs} pairs of teammates and ${d.links.changed} drivers who changed teams tell the drivers and the cars apart.`;
export function splitSay(d: DriverCar, code: string | null, last: Name): string {
  const s = d.drivers.find((x) => x.code === code);
  if (!s) return linksSay(d);
  const who = last(s.code), wet = d.dry ? "" : " This race was wet, so its own pace is not split.";
  if (!s.driver || !s.car) return `${who} had only ${s.races} dry ${s.races === 1 ? "race" : "races"} before this one, and ${d.least} are needed.${wet}`;
  const driver = s.apart ? `${who}'s own part is ${pc(s.driver[0])} of a lap ${way(s.driver[0])} than the usual driver, with a range from ${span(s.driver[1], s.driver[2])}.`
    : `${who} cannot be told apart from a usual driver. The best guess for the driver's own part is ${pc(s.driver[0])} of a lap ${way(s.driver[0])}, but it could be anything from ${span(s.driver[1], s.driver[2])}.`;
  const car = ` The car's part this season is ${pc(s.car[0])} ${way(s.car[0])} than the middle car, with a range from ${span(s.car[1], s.car[2])}.`;
  const day = s.day === null ? (d.dry ? ` ${who} has too few clean laps in this race to split its pace.` : wet) : ` On this day, driver and car together were ${pc(s.day)} ${way(s.day)} than the middle car.`;
  return driver + car + day;
}
export const splitWarn = (d: DriverCar) => (d.slowed ? "At Monaco 2025 some cars drove slowly on purpose. So the pace of this day is not a normal one. The parts of driver and car come only from the races and qualifyings before it."
  : d.without_monaco === null ? undefined : `Monaco 2025, where some cars drove slowly on purpose, is one of the races behind the parts of the cars. Without it, no car's part moves by more than ${pc(Math.max(0.01, d.without_monaco))}.`);

// --- Rain switch point ---
export type Change = {
  at: number; old: string; new: string; laps: { old: number; new: number; old_cars: number; new_cars: number; both: number; ok: boolean };
  lines?: { lap: number; old: number | null; new: number | null }[]; dots?: [number, 0 | 1, number, string][];
};
export type Wet = { year: number; event: string; name: string; total: number; kinds: Record<string, { laps: number; cars: number; fair: number }>; changes: Change[]; circuit: string | null };
export type Rain = { around: number; least: [number, number, number]; clear: number; races: Wet[]; app: Record<string, Wet> };
export const TYRE: Record<string, string> = { S: "slick", I: "intermediate", W: "full wet" };
const laps = (n: number) => `${n} ${n === 1 ? "lap" : "laps"}`;
/** The middle lap times on both tyres, on the laps that have both. Below zero, the new tyre was quicker. */
export const gaps = (c: Change) => (c.lines ?? []).flatMap((l) => (l.old === null || l.new === null ? [] : [{ lap: l.lap, gap: l.new - l.old }]));
export function changeOfTyres(c: Change): string {
  const now = TYRE[c.new], old = TYRE[c.old], most = `Most cars were on ${now} tyres from lap ${c.at}.`;
  if (!c.laps.ok) return `${most} Only ${laps(c.laps.old)} on ${old} and ${laps(c.laps.new)} on ${now} tyres were on a clear road around that time, and both were seen together on ${c.laps.both ? laps(c.laps.both) : "none of them"}. That is too few to compare the two tyres.`;
  const g = gaps(c), quick = g.filter((x) => x.gap < 0).length;
  return `${most} The ${now} tyre was the quicker one on ${quick || "none"} of the ${laps(g.length)} on which both can be compared.`;
}
export function switchSay(r: Wet): string {
  if (r.changes.length) return r.changes.map(changeOfTyres).join(" ");
  const kinds = Object.entries(r.kinds).sort((a, b) => b[1].laps - a[1].laps), rest = kinds.slice(1);
  if (kinds.length === 1) return kinds[0][0] === "S" ? "Every car drove on slick tyres from start to finish. A dry race has no such moment." : `Every car drove on ${TYRE[kinds[0][0]]} tyres from start to finish. So nobody changed to another kind.`;
  return `There was no such moment. Most cars stayed on ${TYRE[kinds[0][0]]} tyres. ${rest.map(([k, v]) => `${v.cars} ${v.cars === 1 ? "car" : "cars"} tried ${TYRE[k]} tyres for ${laps(v.laps)} in all, and ${v.fair ? `only ${v.fair} of them` : "none of them"} was on a clear road without flags.`).join(" ")} So the two tyres cannot be compared.`;
}

// --- Season what-if ---
export const TABLE_NAME = { real: "The real points", 2003: "As in 2003 to 2009", 1991: "As in 1991 to 2002", wins: "Most wins first" } as const;
export function seasonSay(s: SeasonFile, rules: Rules): string {
  const now = standings(s, rules, "drivers"), was = standings(s, realRules(s.year), "drivers"), name = (r: Row) => s.drivers[r.id].name, wins = rules.table === "wins";
  const count = (r: Row) => (wins ? `${r.places[0]} ${r.places[0] === 1 ? "win" : "wins"}` : `${r.points} points`);
  if (isReal(rules, s.year)) return `With the real rules, ${name(now[0])} was champion in ${s.year} with ${count(now[0])}, ahead of ${name(now[1])} with ${now[1].points}.`;
  const same = now[0].id === was[0].id;
  const tie = !wins && now[0].points === now[1].points ? " Both have the same points, so the number of wins and then of second places decides." : wins && now[0].places[0] === now[1].places[0] ? " Both have the same number of wins, so second places and then third places decide." : "";
  const moved = now.map((r) => ({ r, by: was.find((x) => x.id === r.id)!.place - r.place })).sort((a, b) => Math.abs(b.by) - Math.abs(a.by))[0];
  // What the change does to the lead. A point is not worth the same in every table, so the worth of a win stands beside it.
  const ahead = now[0].points - now[1].points, before = was[0].points - was[1].points, win = (t: Rules["table"]) => TABLES[t === "wins" ? "real" : t][0], pts = (v: number) => `${v} ${v === 1 ? "point" : "points"}`;
  const lead = wins || !ahead ? "" : ` The lead is ${pts(ahead)}, where a win gives ${win(rules.table)}. With the real rules${same ? "" : ` ${name(was[0])}'s lead`} ${same ? "it " : ""}was ${pts(before)}, where a win gives ${win("real")}.`;
  const move = moved.by ? ` The largest move is ${name(moved.r)}'s, from ${ordinal(moved.r.place + moved.by)} to ${ordinal(moved.r.place)}.` : " Nobody changes place.";
  // Do the sprints decide who is champion with this table?
  const other = !wins && rules.table !== "real" && hadSprints(s.year) ? standings(s, { ...rules, sprints: !rules.sprints }, "drivers") : null;
  const sprints = other && other[0].id !== now[0].id ? ` The sprints decide this: ${rules.sprints ? "without them" : "if they counted too"}, it would be ${name(other[0])}, ${other[0].points === other[1].points ? `level with ${name(other[1])} on ${other[0].points} points but ${other[0].places[0] > other[1].places[0] ? "with more wins" : "with better places"}` : `with ${other[0].points} points to ${name(other[1])}'s ${other[1].points}`}.` : "";
  return `${name(now[0])} would ${same ? "still " : ""}have been champion in ${s.year} with ${count(now[0])}, ahead of ${name(now[1])} with ${wins ? now[1].places[0] : now[1].points}${same ? "" : `. The real champion was ${name(was[0])}`}.${lead}${sprints}${tie}${move}`;
}
/** Every rule that decides the points of one season. */
export function rulesOf(s: SeasonFile): string[] {
  const y = s.year, short = s.races.filter((r) => r.laps / r.planned < 0.75);
  return [
    "The first ten of a Grand Prix score 25, 18, 15, 12, 10, 8, 6, 4, 2 and 1 points.",
    ...(y >= 2019 && y <= 2024 ? [`One point for the fastest lap, if the driver finished in the first ten${y >= 2022 ? " and at least half the distance was driven" : ""}.`] : ["No point for the fastest lap."]),
    y < 2021 ? "No sprints." : `${s.races.filter((r) => r.sprint.length).length} sprints. ${y === 2021 ? "The first three score 3, 2 and 1 points." : "The first eight score 8 points down to 1."}`,
    y <= 2021 ? "Less than 75% of the distance gives half points." : "A shortened race gives points from a smaller table, by the distance that was driven.",
    ...(short.length ? short.map((r) => `${r.name}: ${r.laps} of ${r.planned} laps counted, so ${y <= 2021 ? "half points" : y === 2022 ? "full points, because that year's rule spoke only of races that were not restarted" : "fewer points"}.`) : [`No race of ${y} was that short.`]),
    "A disqualified car scores nothing. Equal points are decided by wins, then second places, and so on, in Grands Prix only.",
    ...s.excluded.map((x) => x.why), ...s.taken.map((x) => x.why),
  ];
}
/** Who scored the point for the fastest lap in a race, or nobody. */
export const extraPoint = (s: SeasonFile, i: number) => { const d = fastestPoint(s.races[i], s.year); return d ? s.drivers[d].name : null; };

// --- Race report ---
export const textOf = (s: Sentence) => { let i = 0; return s.pattern.replace(/\{\}/g, () => s.facts[i++].v); };
export const PARTS: [string, string][] = [["result", "The result"], ["start", "The start"], ["lead", "The lead"], ["tyres", "The winner's tyres"], ["out", "Who did not finish"], ["numbers", "Fastest lap and places gained"], ["pages", "What the other pages add"], ["season", "The season"]];
export { list };
