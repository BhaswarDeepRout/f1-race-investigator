import type { Cars, Kind, Mates, Pace, PaceRow } from "./data";
import { TYRES } from "./format";
import type { Snapshot } from "./replay";

/* Sentences filled in by code from the numbers on the page. Nothing here is written by hand for one race. */

export const KINDS: Kind[] = ["slow corners", "medium corners", "fast corners", "straights"];
export const list = (a: string[]) => (a.length < 2 ? (a[0] ?? "") : `${a.slice(0, -1).join(", ")} and ${a[a.length - 1]}`);
export const secs = (v: number, d = 2) => `${Math.abs(v).toFixed(d)} s`;
export const signed = (v: number, d = 2) => `${v < -0.5 * 10 ** -d ? "−" : "+"}${Math.abs(v).toFixed(d)}`;
export const ordinal = (n: number) => `${n}${n % 100 > 10 && n % 100 < 14 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")}`;
type Name = (code: string) => string;

export type MateRow = Mates["teams"][number];
const clear = (g: { low?: number; high?: number }) => g.low! > 0 || g.high! < 0;
/** Closer than this, two paces are called level. */
const LEVEL = 0.05;
/** True when shared laps and true race pace do not tell the same story: they point opposite ways and one of them is clear, or one is clear and the other small and unsure. */
export function disagree(t: MateRow): boolean {
  if (t.gap === undefined || !t.pace) return false;
  const a = { gap: t.gap, sure: clear(t) }, b = { gap: t.pace.gap, sure: clear(t.pace) };
  if (!a.sure && !b.sure) return false;
  const other = (x: typeof a, y: typeof a) => x.sure && !y.sure && Math.abs(y.gap) < Math.abs(x.gap) / 2;
  return Math.sign(a.gap) !== Math.sign(b.gap) || other(a, b) || other(b, a);
}
/** Which teammate was faster, where, and what else differed. When true race pace says something else, that comes first. */
export function matesSay(t: MateRow, last: Name, least = 5): string {
  const [A, B] = t.drivers.map(last), p = t.pace;
  const quick = (g: number) => (g > 0 ? A : B), slow = (g: number) => (g > 0 ? B : A);
  const paceWords = !p ? "" : Math.abs(p.gap) < LEVEL ? "they were level" : `${quick(p.gap)} was ${secs(p.gap)} a lap faster${clear(p) ? "" : ", which is within the normal spread"}`;
  if (t.gap === undefined) {
    return `${A} and ${B} cannot be compared lap by lap here: they share only ${t.laps} ${t.laps === 1 ? "lap" : "laps"} that both drove clean on the same kind of tyre, and ${least} are needed.${p ? ` In true race pace ${paceWords}.` : ""}`;
  }
  const unsure = !clear(t), sign = t.gap > 0 ? 1 : -1, faster = quick(t.gap), slower = slow(t.gap);
  const over = `${t.laps} laps that both drove clean on the same kind of tyre`;
  let first: string;
  if (disagree(t)) {
    const shared = unsure ? `there was no clear difference between ${A} and ${B}` : `${faster} was ${secs(t.gap)} a lap faster than ${slower}`;
    first = `Two measures disagree. Over ${over}, ${shared}. But in true race pace, with tyres, fuel and traffic taken out, ${paceWords}.`;
  } else {
    first = unsure
      ? `No clear difference. Over ${t.laps} shared laps, ${A} and ${B} were ${secs(t.gap)} a lap apart, which is within the normal spread.`
      : `${faster} was ${secs(t.gap)} a lap faster than ${slower}, over ${over}.`;
    if (p) first += ` In true race pace ${paceWords}${!unsure && clear(p) ? " as well" : ""}.`;
  }
  const sorted = [...t.corners!].map((c) => ({ name: c.name, v: c.gap * sign })).sort((a, b) => b.v - a.v), won = sorted.slice(0, 2).filter((c) => c.v >= 0.02), lost = sorted[sorted.length - 1];
  const where = won.length ? ` On the shared laps, ${unsure ? `${faster} gained most` : "most of it came"} around ${won.length > 1 ? "turns" : "turn"} ${list(won.map((c) => `${c.name} (${secs(c.v)})`))}.` : "";
  const back = lost.v <= -0.02 ? ` ${slower} was quicker around turn ${lost.name}, by ${secs(lost.v)}.` : "";
  const old = Math.round(t.older!), tyres = Math.abs(old) >= 3 ? ` There, ${old > 0 ? B : A}'s tyres were usually ${Math.abs(old)} laps older, which can explain part of the gap.` : "";
  return first + where + back + tyres;
}

/** Two single laps beside the pace of the whole race. `gap` is how much slower the second driver was on the lap. */
export function lapAndPaceSay(a: string, b: string, gap: number, p: Pace, last: Name): string {
  const [x, y] = [a, b].map((c) => p.drivers.find((d) => d.code === c)), missing = [a, b].filter((c) => !p.drivers.some((d) => d.code === c));
  if (!x || !y) return `These are single laps. There is no true race pace for ${list(missing.map(last))}: ${p.least} clean laps are needed.`;
  const over = y.pace - x.pace, quick = last(over > 0 ? a : b);
  if (Math.abs(over) < LEVEL) return "These are single laps. Over the whole race, the two were level in true race pace.";
  if (Math.sign(over) !== Math.sign(gap) && Math.abs(gap) >= 0.0005) return `These are single laps, and the whole race says otherwise: in true race pace ${quick} was ${secs(over)} a lap faster.`;
  return `These are single laps. Over the whole race, ${quick} was ${secs(over)} a lap faster in true race pace${Math.abs(gap) >= 0.0005 ? " as well" : ""}.`;
}

/** Where a car won and lost time against the average car. */
export function carsSay(team: string, d: Cars): string {
  const t = d.teams[team];
  if (!t.seconds) return `${team} has only ${t.laps} clean ${t.laps === 1 ? "lap" : "laps"} on a clear road here, and ${d.least} are needed.`;
  const has = KINDS.map((k, i) => ({ k, v: t.seconds![i], here: d.sections.some((s) => s.kind === k) })).filter((x) => x.here);
  const won = has.filter((x) => x.v <= -0.03).sort((a, b) => a.v - b.v), lost = has.filter((x) => x.v >= 0.03).sort((a, b) => b.v - a.v), all = has.reduce((s, x) => s + x.v, 0);
  const each = (l: typeof has) => list(l.map((x, i) => `${secs(x.v)}${i ? "" : " a lap"} ${x.k === "straights" ? "on the" : "in"} ${x.k}`));
  const parts = won.length && lost.length ? `gained ${each(won)}, and lost ${each(lost)}` : won.length ? `gained ${each(won)}` : lost.length ? `lost ${each(lost)}` : "was within 0.03 s of the average car everywhere";
  return `Against the average car, ${team} ${parts}. Together that is ${secs(all)} a lap ${all < 0 ? "faster" : "slower"}, over ${t.laps} laps on a clear road.`;
}

/** Drivers whose pace cannot be told apart from the fastest one. */
export const level = (p: Pace) => p.drivers.filter((d) => d.low <= p.drivers[0].high);
/** Place in the order by one figure, 1 for the fastest. */
export const rankBy = (p: Pace, f: (d: PaceRow) => number) => new Map([...p.drivers].sort((a, b) => f(a) - f(b)).map((d, i) => [d.code, i + 1]));
export function paceSay(p: Pace, last: Name): string {
  const top = level(p), raw = rankBy(p, (d) => d.raw), now = rankBy(p, (d) => d.pace), quick = [...raw].find(([, r]) => r === 1)![0];
  const first = top.length === 1
    ? `${last(top[0].code)} had the best pace, ${secs(p.drivers[1].pace - top[0].pace)} a lap ahead of ${last(p.drivers[1].code)}.`
    : `${list(top.slice(0, 4).map((d) => last(d.code)))}${top.length > 4 ? ` and ${top.length - 4} more` : ""} had the best pace, too close to separate.`;
  const plain = quick === top[0].code ? ` ${last(quick)} also had the best plain average.` : ` By plain average lap time it would have been ${last(quick)}.`;
  const move = [...now].map(([c, n]) => ({ c, by: raw.get(c)! - n })).sort((a, b) => Math.abs(b.by) - Math.abs(a.by))[0];
  const moved = Math.abs(move.by) >= 2 ? ` ${last(move.c)} changes most: ${ordinal(raw.get(move.c)!)} by plain average, ${ordinal(now.get(move.c)!)} by true pace.` : "";
  return first + plain + moved;
}

/** Two laps started together: who is ahead at the end, and by how much along the way. `lost` is what the ghost has lost at evenly spaced places. */
export function ghostSay(you: string, ghost: string, lost: ArrayLike<number>): string {
  const n = lost.length, end = lost[n - 1];
  let most = 0, least = 0;
  for (let i = 0; i < n; i++) { if (lost[i] > lost[most]) most = i; if (lost[i] < lost[least]) least = i; }
  const first = Math.abs(end) < 0.0005 ? `${you} and the ghost of ${ghost} finish level.` : `${end > 0 ? you : ghost} finishes ${secs(end, 3)} ahead.`;
  const other = end >= 0 ? least : most, was = lost[other], lead = Math.abs(was) >= 0.02 && Math.sign(was) !== Math.sign(end);
  return first + (lead ? ` ${end >= 0 ? ghost : you} was ahead by up to ${secs(was)}, ${Math.round((other / (n - 1)) * 100)}% of the way round.` : ` ${end >= 0 ? you : ghost} was never clearly behind.`);
}

/** Where the followed driver is, from the moment shown and nothing later. */
export function replaySay(s: Snapshot, code: string, last: Name, total: number): string {
  const i = s.cars.findIndex((c) => c.code === code), me = s.cars[i], who = last(code);
  if (!s.started || s.clock <= 2) return `${who} starts ${ordinal(me.order)} of ${s.cars.length}. Press play to run the race.`;
  if (me.state === "out") return `${who} is out of the race, after ${me.lap} ${me.lap === 1 ? "lap" : "laps"}.`;
  if (me.state === "no data") return `There is no data for ${who} on this lap.`;
  const stops = me.stops ? `${me.stops} ${me.stops === 1 ? "stop" : "stops"}` : "no stop yet";
  if (me.state === "finished") return `${who} finishes ${ordinal(me.order)}, after ${stops.replace(" yet", "")}. Penalties given after the race are not included.`;
  const front = s.cars[i - 1], back = s.cars[i + 1], near: string[] = [];
  if (front && me.toAhead !== null) near.push(`${me.toAhead.toFixed(1)} s behind ${last(front.code)}`);
  if (back && back.toAhead !== null) near.push(`${back.toAhead.toFixed(1)} s ahead of ${last(back.code)}`);
  const tyre = me.tyre === "?" ? "" : `, on ${TYRES[me.tyre].toLowerCase()} tyres${me.age ? ` that are ${me.age} ${me.age === 1 ? "lap" : "laps"} old` : ""}`;
  const flag = s.status === "red flag" ? " The race is stopped." : s.status.includes("safety car") ? ` The ${s.status} is out.` : "";
  return `Lap ${s.lap} of ${total}: ${who} is ${me.state === "pit" ? "in the pit lane, " : ""}${ordinal(me.order)}${near.length ? `, ${list(near)}` : ""}${tyre}, with ${stops}.${flag}`;
}
