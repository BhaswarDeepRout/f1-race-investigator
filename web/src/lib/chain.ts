/** The words of the five pages of batch 5: places, passes, gaps and chances. They say what happened, never whose fault or merit it was. */
import chainScores from "./chain-scores.json";
import type { Duel, Following, Lucky, Overtake, Racecraft, Safety, Turn, Turning } from "./data";
import { list, ordinal, secs } from "./say";

type Name = (code: string) => string;
const pct = (v: number) => (v > 0 && v < 0.01 ? "under 1%" : `${Math.round(v * 100)}%`);
const n = (v: number, one: string, many = `${one}s`) => `${v || "no"} ${v === 1 ? one : many}`;
const chanceOf = (v: number) => `${/^(8|11%|18%)/.test(pct(v)) ? "an" : "a"} ${pct(v)}`;
export const DEFENDED = 10; // laps before defending is shown as a share

// --- Racecraft ---
export function racecraftSay(d: Racecraft, code: string, last: Name): string {
  const who = last(code), s = d.starts[code], t = d.drivers[code];
  const start = !s ? (d.not_on_grid.includes(code) ? `${who} did not start from the grid, or stopped on lap 1, so there is no start to measure.` : `${who} did not finish lap 1.`)
    : `${who} started ${ordinal(s.grid)} and ended lap 1 ${ordinal(s.after)}: ${s.won === 0 ? "no place won or lost" : `${n(Math.abs(s.won), "place")} ${s.won > 0 ? "won" : "lost"}`} against the cars that got through it.`;
  const passes = `After that, ${who} made ${n(t.made, "overtake")} and was ${t.lost === 0 ? "never overtaken" : t.lost === 1 ? "overtaken once" : `overtaken ${t.lost} times`}.`;
  const { laps, held } = t.defending;
  return `${start} ${passes} ${laps ? `${n(laps, "lap")} began with another car less than a second behind${laps >= DEFENDED ? `, and ${who} was still ahead after ${held === laps ? "all of them" : `${held} of them, ${pct(held / laps)}`}` : `, too few for a share`}.` : "No lap on a clear track began with another car less than a second behind."}`;
}

// --- Overtake chance ---
const PUSH: Record<keyof Duel["push"], [string, string]> = {
  usual: ["passes are common here at this gap", "passes are rare here at this gap"], pace: ["the car behind was the quicker one so far", "the car behind was not quicker so far"],
  gap: ["the gap was small", "the gap was not that small"], tyres: ["its tyres were fresher or softer", "its tyres were not fresher or softer"], queue: ["the car ahead was on its own", "the car ahead was itself held up"],
};
/** The input that moved the chance most, and what it says. */
export function reasonOf(d: Duel): string {
  const [k, v] = (Object.entries(d.push) as [keyof Duel["push"], number][]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1]))[0];
  return PUSH[k][v > 0 ? 0 : 1];
}
export function overtakeSay(d: Duel, last: Name): string {
  const a = last(d.back), b = last(d.front);
  return `Lap ${d.lap} began with ${a} ${secs(d.gap, 1)} behind ${b}. From what was known then, the chance of a pass on this lap was ${pct(d.chance)}, against ${pct(d.usual)} for any car at this gap here. What moved it most: ${reasonOf(d)}. ${d.passed ? `${a} did get past.` : `${b} was still ahead at the end of it.`}`;
}
/** Laps in a row by the same two cars. */
export function duels(d: Overtake): Duel[][] {
  const out: Duel[][] = [], open = new Map<string, Duel[]>();
  for (const q of d.laps) {
    const k = `${q.back} ${q.front}`, run = open.get(k);
    if (run && q.lap - run[run.length - 1].lap <= 1) run.push(q);
    else { const fresh = [q]; open.set(k, fresh); out.push(fresh); }
  }
  return out.sort((a, b) => a[0].lap - b[0].lap);
}

// --- Following another car ---
const ON_PURPOSE = " At Monaco some cars drove slowly on purpose, with others behind them, so much of this loss is not the price of following.";
export function followingSay(d: Following, team: string | null, monaco = false): string {
  return `${followingNumbers(d, team)}${monaco ? ON_PURPOSE : ""}`;
}
function followingNumbers(d: Following, team: string | null): string {
  const seen = Object.entries(d.teams).filter(([, t]) => t.close), q = team ? d.teams[team] : undefined;
  if (!Object.keys(d.teams).length) return "Too few laps on tyres for the dry were driven both close behind another car and on a clear road, so nothing can be compared in this race.";
  const mean = seen.length ? seen.reduce((s, [, t]) => s + t.close!.lost, 0) / seen.length : null;
  const field = mean === null ? "" : ` The average team lost ${secs(mean)} here. In earlier seasons it was ${secs(d.earlier.close)}.`;
  if (!q?.close) return `${team} has too few laps less than a second behind another car, or too few on a clear road, to compare.${field}`;
  const { lost, held } = q.close, way = lost > 0 ? `lost ${secs(lost)} a lap` : `lost no time (${secs(lost)} a lap quicker)`;
  const why = lost <= 0.05 ? "" : held >= lost ? " All of that can be explained by the pace of the car ahead: a car that is stuck behind a slower one can at best do its lap time." : held > 0.05 ? ` The pace of the car ahead explains ${secs(held)} of it.` : " The pace of the car ahead explains almost none of it.";
  return `Less than a second behind another car, ${team} ${way}, against the same cars' laps on a clear road with the same tyres and tyre age.${why}${field}`;
}
export const TEAMS_ALIKE = "No difference between teams could be shown.";

// --- Safety car luck ---
export const periodName = (p: { first: number; last: number; kinds: string[] }) => `${p.first === p.last ? `Lap ${p.first}` : `Laps ${p.first} to ${p.last}`}, ${list(p.kinds)}`;
type Period = Safety["periods"][number];
const why = (c: Lucky, just: number) => (c.stopped ? `stopped ${c.on_last_lap ? "on its last lap" : "during it"}${c.free ? ", with a free tyre change under the red flag as well" : ""}` : c.free ? `changed tyres for free under the red flag${c.just_before ? `, but had paid for a stop in the ${just} laps before that` : ""}` : c.just_before ? `had stopped in the ${just} laps before it` : "did not stop");
/** A few words beside each car. */
export const stopNote = (c: Lucky) => (c.stopped ? (c.on_last_lap ? "stopped on its last lap" : "stopped during it") : c.free ? (c.just_before ? "free change, had just paid" : "free tyre change") : c.just_before ? "stopped just before" : "");
/** Who changed tyres while the race was stopped, and who had paid for a stop shortly before. */
export function freeSay(p: Period, just: number, last: Name): string | null {
  const free = p.cars.filter((c) => c.free), names = (q: Lucky[]) => list(q.map((c) => last(c.drv)));
  if (!free.length) return null;
  const paid = free.filter((c) => c.just_before), rest = free.filter((c) => !c.just_before);
  const who = free.length === p.cars.length ? `All ${free.length} cars` : names(free);
  return `${who} changed tyres for free while the race was stopped: that costs no pit stop, so it is not counted as one. ${paid.length ? `${names(paid)} had already paid for a stop in the ${just} laps before that.${rest.length ? ` ${names(rest)} had not.` : ""}` : `Nobody had paid for a stop in the ${just} laps before that.`}`;
}
/** Why the places are taken one lap after the end of a period. */
export function lateSay(p: Period, last: Name): string | null {
  const late = p.cars.filter((c) => c.on_last_lap);
  return p.end > p.last ? `${late.length ? list(late.map((c) => last(c.drv))) : "A car"} stopped on the last lap of it. Such a stop costs its places one lap later, so for every car the order after lap ${p.end} is used, with the lap out of the pits.` : null;
}
export function safetySay(d: Safety, period: number, code: string | null, last: Name): string {
  const p = d.periods[period], c = p?.cars.find((x) => x.drv === code), usual = d.usual_stop.places;
  const { under, clear } = chainScores.safety;
  const costs = `In other races of 2024 and 2025, a stop cost ${Math.abs(under).toFixed(1)} places while the race was slowed down, and ${Math.abs(clear).toFixed(1)} on a clear track.`;
  if (!p) return `There was no safety car period in this race that can be measured.${usual === null ? "" : ` A stop on a clear track cost ${Math.abs(usual).toFixed(1)} places here.`} ${costs}`;
  if (!c) return `${code ? `${last(code)} was not running at both ends of this period.` : ""} ${costs}`.trim();
  const places = c.places === 0 ? `kept ${ordinal(c.before)} place` : `went from ${ordinal(c.before)} to ${ordinal(c.after)}, ${n(Math.abs(c.places), "place")} ${c.places > 0 ? "gained" : "lost"}`;
  const lead = (at: number, v: number) => (at === 1 ? "in the lead" : `${secs(v, 1)} behind the leader`);
  return `${last(code!)} ${places} between the last lap before it and ${p.end > p.last ? `lap ${p.end}, one lap after it,` : "the end of it,"} and ${why(c, d.just)}. Before it, ${last(code!)} was ${lead(c.before, c.gap_before)}, and after it ${lead(c.after, c.gap_after)}. ${costs}`;
}

// --- Turning points ---
const STATE: Record<string, string> = { g: "the track was clear again", y: "a yellow flag was shown", v: "the virtual safety car came out", s: "the safety car came out", r: "the race was stopped with a red flag" };
export function factsOf(t: Turn, last: Name): string {
  const early = t.facts.flatMap((f) => (f.what === "stopped before" ? [last(f.who)] : [])), said = t.facts.filter((f) => f.what !== "stopped before").map((f) => {
    if (f.what === "state") return "gy".includes(f.to) && "svr".includes(f.was) ? "racing began again" : STATE[f.to];
    if ("on" in f) return `${last(f.who)} got in front of ${last(f.on)}`;
    return `${last(f.who)} ${f.what === "stop" ? "went into the pits" : f.what === "lead" ? "took the lead" : "dropped out"}`;
  });
  const pits = early.length ? ` ${list(early)} had gone into the pits on the lap before.` : "";
  return said.length ? `On that lap, ${list(said)}.${pits}` : "Nothing that the timing data names happened on that lap: the gaps and the pace moved it.";
}
export function turningSay(d: Turning, lap: number, last: Name): string {
  const now = Object.entries(d.chance).flatMap(([c, v]) => (v[lap - 1] === null || v[lap - 1] === undefined ? [] : [[c, v[lap - 1]!] as [string, number]])).sort((a, b) => b[1] - a[1]), t = d.points.filter((p) => p.lap === lap).sort((a, b) => Math.abs(b.after - b.before) - Math.abs(a.after - a.before))[0];
  const said = `When lap ${lap} ended, ${last(now[0][0])} had ${chanceOf(now[0][1])} chance to win${now[1] && now[1][1] >= 0.01 ? `, then ${last(now[1][0])} with ${pct(now[1][1])}` : ""}. Only what was known on that lap is used.`;
  return t ? `${said} On this lap the chance of ${last(t.code)} went from ${pct(t.before)} to ${pct(t.after)}. ${factsOf(t, last)}` : said;
}
