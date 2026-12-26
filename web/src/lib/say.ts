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
/** Which teammate was faster, where, and what else differed. */
export function matesSay(t: MateRow, last: Name, least = 5): string {
  const [A, B] = t.drivers.map(last);
  if (t.gap === undefined) return `${A} and ${B} cannot be compared here: they share only ${t.laps} ${t.laps === 1 ? "lap" : "laps"} that both drove clean on the same kind of tyre, and ${least} are needed.`;
  const unsure = t.low! <= 0 && t.high! >= 0, slower = t.gap > 0 ? B : A, faster = t.gap > 0 ? A : B, sign = t.gap > 0 ? 1 : -1;
  const first = unsure
    ? `No clear difference. Over ${t.laps} shared laps, ${A} and ${B} were ${secs(t.gap)} a lap apart, which is within the normal spread.`
    : `${faster} was ${secs(t.gap)} a lap faster than ${slower}, over ${t.laps} laps that both drove clean on the same kind of tyre.`;
  const sorted = [...t.corners!].map((c) => ({ name: c.name, v: c.gap * sign })).sort((a, b) => b.v - a.v), won = sorted.slice(0, 2).filter((c) => c.v >= 0.02), lost = sorted[sorted.length - 1];
  const where = won.length ? ` ${unsure ? `${faster} gained most` : "Most of it came"} around ${won.length > 1 ? "turns" : "turn"} ${list(won.map((c) => `${c.name} (${secs(c.v)})`))}.` : "";
  const back = lost.v <= -0.02 ? ` ${slower} was quicker around turn ${lost.name}, by ${secs(lost.v)}.` : "";
  const old = Math.round(t.older!), tyres = Math.abs(old) >= 3 ? ` On these laps, ${old > 0 ? B : A}'s tyres were usually ${Math.abs(old)} laps older, which can explain part of the gap.` : "";
  return first + where + back + tyres;
}

/** Where a car won and lost time against the average car. */
export function carsSay(team: string, d: Cars): string {
  const t = d.teams[team];
  if (!t.seconds) return `${team} has only ${t.laps} clean ${t.laps === 1 ? "lap" : "laps"} here, and ${d.least} are needed.`;
  const has = KINDS.map((k, i) => ({ k, v: t.seconds![i], here: d.sections.some((s) => s.kind === k) })).filter((x) => x.here);
  const won = has.filter((x) => x.v <= -0.03).sort((a, b) => a.v - b.v), lost = has.filter((x) => x.v >= 0.03).sort((a, b) => b.v - a.v), all = has.reduce((s, x) => s + x.v, 0);
  const each = (l: typeof has) => list(l.map((x, i) => `${secs(x.v)}${i ? "" : " a lap"} ${x.k === "straights" ? "on the" : "in"} ${x.k}`));
  const parts = won.length && lost.length ? `gained ${each(won)}, and lost ${each(lost)}` : won.length ? `gained ${each(won)}` : lost.length ? `lost ${each(lost)}` : "was within 0.03 s of the average car everywhere";
  return `Against the average car, ${team} ${parts}. Together that is ${secs(all)} a lap ${all < 0 ? "faster" : "slower"}, over ${t.laps} clean laps.`;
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
