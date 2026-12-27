/** The words and numbers of the five pages of batch 6: how teams change from race to race. They say what was measured, never whose fault or merit it was, and never that a part caused a change. */
import { list, ordinal, signed } from "./say";

export type Shares = { name: string; year: number; full: number; slow: number; fast: number };
export type FitTeam = { team: string; last: number; average: number; forecast: number; suits: number; without: number | null; races: number; real: number | null };
export type Fit = { slowed: boolean; uses_circuit: boolean; wet: boolean; last_dry: string; previous: Shares & { event: string }; here: Shares; teams: FitTeam[] };
export type Day = { event: string; name: string; date: string; wet: boolean; here: boolean };
export type Shift = { at: number; first: number; last: number; size: number; before: number; after: number; qualifying?: number | null };
type Found = { change: Shift | null; chance: number | null; reported?: boolean };
export type Upgrades = { sure: number; least: number; slowed: boolean; days: Day[]; links: (string | null)[]; teams: Record<string, { pace: (number | null)[]; parts: (string[] | null)[]; races: number; without?: Found | null } & Found> };
export type Growth = { form: (number | null)[]; races: number; trend: number | null; chance: number | null; reported: boolean; qualifying: number | null; without?: { trend: number; chance: number; reported: boolean } };
export type Development = { slowed: boolean; sure: number; half: number; days: Day[]; teams: Record<string, Growth> };
export type Lean = { guess: number; usual: number | null; straight: number; slow: number | null; fast: number | null; laps: number };
export type Setup = { least: number; sections: { start: number; end: number; kind: string }[]; teams: Record<string, Lean> };
export type End = "finished" | "mechanical" | "crash" | "other" | "unknown" | "disqualified" | "did not start";
export type Record_ = { starts: number; stops: number; share: number; low: number; high: number; season: { starts: number } & Record<Exclude<End, "did not start">, number> };
export type Reliability = { laps: number; since: number; field: number; hold: number; named: Record<"mechanical" | "crash" | "other" | "unknown", number>; teams: Record<string, Record_>; cars: { drv: string; team: string; laps: number; end: End }[] };

export const pc = (v: number, d = 2) => `${Math.abs(v).toFixed(d)}%`;
export const way = (v: number) => (v < 0 ? "quicker" : "slower");
export const middle = (v: number) => (Math.abs(v) < 0.005 ? "level with the middle team" : `${pc(v)} ${way(v)} than the middle team`);
const chance = (p: number) => (p < 0.001 ? "fewer than 1 in 1,000" : `${(100 * p).toFixed(p < 0.1 ? 1 : 0)}%`);
/** A place inside a sentence: "from the Netherlands". */
export const the = (place: string) => (/^(Netherlands|United States)$/.test(place) ? `the ${place}` : place);
const many = (v: number, one: string) => `${v} ${one}${v === 1 ? "" : "s"}`;

// --- Monaco 2025 ---
export const SLOWED = "At Monaco 2025 some cars drove slowly on purpose. So its race pace is not a normal one.";
/** The race that a warning is about, for pages that show true race pace of one race. */
export const slowed = (race: string) => (race === "2025-monaco" ? SLOWED : undefined);
export function fitWarn(d: Fit): string | undefined {
  if (!d.slowed) return undefined;
  if (d.here.name === "Monaco") return `${SLOWED} The order "In the race" cannot show how good the expected order was.`;
  const by = (k: "forecast" | "without") => [...d.teams].sort((a, b) => a[k]! - b[k]!).map((t) => t.team).join(), most = Math.max(...d.teams.map((t) => Math.abs(t.forecast - t.without!)));
  return `${SLOWED} It is one of the races behind this order. Without it, no team moves by more than ${pc(most)} of a lap${by("forecast") === by("without") ? ", and the order stays the same" : ", but the order changes"}.`;
}
const names = (d: Record<string, { reported?: boolean; without?: { reported?: boolean } | null }>, f: (now: boolean, less: boolean) => boolean) => Object.keys(d).filter((n) => f(Boolean(d[n].reported), Boolean(d[n].without?.reported))).sort();
function holds(d: Record<string, { reported?: boolean; without?: { reported?: boolean } | null }>, one: string): string {
  const kept = names(d, (a, b) => a && b), lost = names(d, (a, b) => a && !b), more = names(d, (a, b) => !a && b);
  return `${SLOWED} Without that race, ${[kept.length ? `the ${one} of ${list(kept)} still stands out` : "", lost.length ? `that of ${list(lost)} no longer does` : "", more.length ? `a ${one} of ${list(more)} would stand out too` : ""].filter(Boolean).join(", and ") || `still no ${one} stands out`}.`;
}
export const changeWarn = (d: Upgrades) => (d.slowed ? holds(d.teams, "change") : undefined);
export const growthWarn = (d: Development) => (d.slowed ? holds(d.teams, "trend") : undefined);

// --- Track fit ---
export type By = "last" | "forecast" | "real";
export const orderBy = (d: Fit, by: By): FitTeam[] => [...d.teams].sort((a, b) => (a[by] ?? 99) - (b[by] ?? 99));
export function fitSay(d: Fit, team: string): string {
  const order = orderBy(d, "forecast"), first = order[0], me = d.teams.find((t) => t.team === team) ?? first, at = order.indexOf(me) + 1;
  const lead = `Before ${the(d.here.name)}, ${first.team} was expected to be the quickest car, ${middle(first.forecast)}.`;
  const mine = me === first ? "" : ` ${me.team} was expected to be ${ordinal(at)}, ${middle(me.forecast)}.`;
  const real = d.wet ? " It rained in the race, so it cannot show whether that was right." : me.real === null ? ` ${me.team} has too few clean laps in the race to compare.` : ` In the race ${me.team} was ${ordinal(orderBy(d, "real").indexOf(me) + 1)}, ${middle(me.real)}.`;
  return `${lead}${mine}${real}${d.uses_circuit ? "" : " This comes from the season so far. The kind of circuit is shown, but could not be proved to matter."}`;
}

// --- Upgrade tracker ---
/** The last race with a pace before a change. */
export const dayBefore = (pace: (number | null)[], at: number) => { let i = at - 1; while (i > 0 && pace[i] === null) i--; return i; };
const span = (d: Upgrades, c: Shift) => (c.first === c.last ? `only with ${the(d.days[c.first].name)}` : `anywhere from ${the(d.days[c.first].name)} to ${the(d.days[c.last].name)}`);
export function changeSay(d: Upgrades, team: string): string {
  const t = d.teams[team], c = t.change;
  if (!c || t.chance === null) return `${team} has too few dry races this season to look for a change.`;
  const from = the(d.days[c.at].name), less = t.without?.reported && t.without.change && t.without.change.at !== c.at ? ` Without Monaco, ${the(d.days[t.without.change.at].name)} is the clearest.` : "";
  return t.reported ? `${team}'s pace changed during the season: later the car was ${pc(c.size)} of a lap ${way(c.size)} against the middle team than before. The clearest start is ${from}, but it could have started ${span(d, c)}.${less} Only ${chance(t.chance)} of random orders of the same races show a change as clear.`
    : `No change in ${team}'s pace stands out from the usual ups and downs between races. The clearest one starts at ${from}, and ${chance(t.chance)} of random orders of the same races show one as clear.`;
}
export function partsSay(d: Upgrades, team: string, i: number): string {
  const p = d.teams[team].parts[i], where = d.days[i].name;
  if (!d.links[i]) return `${where}: there is no document in our source for this race.`;
  return p === null ? `${where}: the page of ${team} could not be read.` : p.length ? `${where}: ${team} declared ${list(p)}.` : `${where}: ${team} declared no new part.`;
}

// --- Development race ---
/** Teams in the order of their recent form after a race. */
export const orderAfter = (d: Development, i: number): string[] => Object.keys(d.teams).sort((a, b) => (d.teams[a].form[i] ?? 99) - (d.teams[b].form[i] ?? 99));
export function growthSay(d: Development, team: string): string {
  const t = d.teams[team], found = Object.entries(d.teams).filter(([, x]) => x.reported).sort((a, b) => a[1].trend! - b[1].trend!);
  if (t.trend === null || t.chance === null) return `${team} has too few dry races this season to look for a trend.`;
  const mine = t.reported ? `${team} got ${pc(t.trend)} of a lap ${way(t.trend)} against the middle team from the first dry race to the last. Only ${chance(t.chance)} of random orders of the same races show a trend as clear.`
    : `${team} did not clearly gain or lose against the others over the season: ${chance(t.chance)} of random orders of the same races show a trend as clear.`;
  const others = found.filter(([n]) => n !== team).map(([n, x]) => `${n} (${pc(x.trend!)} ${way(x.trend!)})`);
  return `${mine}${others.length ? ` Clear trends elsewhere: ${list(others)}.` : found.length ? " No other team has a clear trend." : " No team has a clear trend."}`;
}

// --- Set-up guess ---
const SLIGHT = 0.5;
export const leaning = (v: number) => (v >= SLIGHT ? "straight-line speed" : v <= -SLIGHT ? "grip in corners" : "neither side");
export const corner = (t: Lean) => { const v = [t.slow, t.fast].filter((x): x is number => x !== null); return v.reduce((a, b) => a + b, 0) / v.length; };
export function setupSay(d: Setup, team: string | null): string {
  const t = team ? d.teams[team] : undefined;
  if (!Object.keys(d.teams).length) return "It rained, and the few laps on tyres for the dry say nothing about a set-up. So there is no guess for this race.";
  if (!t) return `${team} has too few laps on a clear road for a guess.`;
  const g = leaning(t.guess), move = t.usual === null ? null : t.guess - t.usual;
  const usual = move === null ? "" : Math.abs(move) < SLIGHT ? ` That is about what ${team} usually does this season.` : ` That is more towards ${move > 0 ? "straight-line speed" : "grip in corners"} than usual for this team this season.`;
  return `Only a guess, because just the speed on the straights could be confirmed, not a set-up. ${g === "neither side" ? `${team} was in the middle, with no clear lean to speed or grip` : `${team} leaned towards ${g}`}. Against the middle team it was ${signed(t.straight, 1)} km/h on the straights and ${signed(corner(t), 1)} km/h in corners.${usual}`;
}

// --- Reliability ---
export const WHY: Record<End, string> = { finished: "Took the flag or was still running", mechanical: "A part failed", crash: "Stopped after a noted collision", other: "Stopped for another named reason", unknown: "Stopped, reason unknown", disqualified: "Disqualified", "did not start": "Did not start" };
export function reliabilitySay(d: Reliability, team: string, last: (c: string) => string): string {
  const t = d.teams[team], out = d.cars.filter((c) => c.team === team && c.end !== "finished");
  const here = out.length ? `${list(out.map((c) => (c.end === "did not start" ? `${last(c.drv)} did not start` : c.end === "disqualified" ? `${last(c.drv)} was disqualified` : `${last(c.drv)} stopped after ${many(c.laps, "lap")} (${c.end === "unknown" ? "reason unknown" : c.end === "crash" ? "a collision was noted" : WHY[c.end].toLowerCase()})`)))}.` : `Both ${team} cars were still running at the end.`;
  return `${here} Before this race, ${team} had stopped in ${t.stops} of ${many(t.starts, "start")} since ${d.since} without a noted collision. Together with the average of all teams, that gives a chance of ${pc(100 * t.share, 0)} for each car, with a range from ${pc(100 * t.low, 0)} to ${pc(100 * t.high, 0)}. The average team has ${pc(100 * d.field, 0)}.`;
}
