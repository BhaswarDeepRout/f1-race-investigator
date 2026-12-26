import { dice, drive, finish, NOISE, placeAt, quantile, realPlan, type Kind, type Plan, type Run, type Sight, type Stop, type StrategyFile } from "./strategy";

const DRY = "SMH";
export type History = { kinds: Kind[]; sets: number };
/** Tyres used up to the end of a lap: the kinds in order, one for each set. Tyres changed during a red flag count as a new set. */
export function historyOf(f: StrategyFile, code: string, upto: number): History {
  const c = f.cars[code], kinds = [c.tyre[0] as Kind];
  for (const n of c.fresh) if (n > 1 && n <= upto) kinds.push(c.tyre[n - 1] as Kind);
  return { kinds, sets: kinds.length };
}
/** What a plan still needs to follow the rules of this race. */
export function needs(f: StrategyFile, before: History, stops: Stop[]): { sets: number; kind: boolean } {
  const r = f.rules ?? { kinds: 2, sets: 2 }, kinds = [...before.kinds, ...stops.map((s) => s.kind)], wet = kinds.some((k) => !DRY.includes(k));
  const another = !wet && new Set(kinds).size < r.kinds, sets = Math.max(0, r.sets - kinds.length);
  return { sets: Math.max(sets, another ? 1 : 0), kind: another };
}
export const legal = (f: StrategyFile, before: History, stops: Stop[]) => { const n = needs(f, before, stops); return n.sets === 0 && !n.kind; };

/** Kinds of tyre that were raced that day, and how old each of them ever got. `known` is false when there were too few clean laps on it to say how fast it is: then it is not offered. */
export function raced(f: StrategyFile): { kind: Kind; oldest: number; known: boolean }[] {
  return (["S", "M", "H", "I", "W"] as Kind[]).map((kind) => ({ kind, known: kind in f.whole.kinds, oldest: Math.max(0, ...Object.values(f.cars).flatMap((c) => [...c.tyre].map((k, i) => (k === kind ? c.age[i] : 0)))) })).filter((k) => k.oldest > 0);
}
/** Why a plan cannot be shown, or null. */
export function refused(f: StrategyFile, before: History, plan: Plan, from: number): string | null {
  const all = [...plan.stops].sort((a, b) => a.lap - b.lap), old = new Map(raced(f).map((k) => [k.kind, k.oldest]));
  for (let i = 1; i < all.length; i++) if (all[i].lap === all[i - 1].lap) return "Two stops cannot be on the same lap.";
  if (!legal(f, before, all)) return f.rules?.words ?? "A dry race needs at least two kinds of tyre.";
  let kind = plan.start, age = plan.age, at = from;
  for (const s of [...all, { lap: f.total, kind, age: 1 } as Stop]) {
    age += s.lap - at;
    if (age > (old.get(kind) ?? 0) + 3) return `Nobody drove a set of these tyres for ${age} laps in this race, so the simulation cannot say what would happen.`;
    kind = s.kind; age = (s.age ?? 1) - 1; at = s.lap;
  }
  return null;
}

export type Spread = { low: number; mid: number; high: number };
const spread = (v: number[]): Spread => ({ low: Math.floor(quantile(v, 0.1)), mid: Math.round(quantile(v, 0.5)), high: Math.ceil(quantile(v, 0.9)) });
/** More places than this between the best and the worst of 8 in 10 runs is of no use: saying that nothing changes has a range of 7 places in 2022 and 2023. */
export const WIDE = 6;
export type Doubt = "outside" | "wide";
/** Why no place may be shown for a changed plan: the simulation does not give the real result for the real plan, or a range is too wide to be useful. */
export function doubt(c: Compared): Doubt | null {
  if (c.truth < c.real.low || c.truth > c.real.high) return "outside";
  return c.real.high - c.real.low > WIDE || c.mine.high - c.mine.low > WIDE ? "wide" : null;
}
/** The plan that "what if" opens with: the first stop that is not free comes five laps earlier, if that is allowed. */
export function openingPlan(f: StrategyFile, code: string): Stop[] {
  const real = realPlan(f, code, 1), i = real.stops.findIndex((s) => !s.free), early = real.stops.map((s, k) => (k === i ? { ...s, lap: Math.max(2, s.lap - 5) } : s));
  return i >= 0 && !refused(f, historyOf(f, code, 1), { ...real, stops: early }, 1) ? early : real.stops;
}
/** What the page shows for a changed plan: both plans start from the real race, on the lap before they first differ. */
export function whatIf(f: StrategyFile, code: string, stops: Stop[]): Compared & { from: number } {
  const real = realPlan(f, code, 1).stops, from = Math.max(1, Math.min(...[...real, ...stops].map((s) => s.lap), f.total) - 1), c = f.cars[code];
  const later = (s: Stop[]): Plan => ({ start: c.tyre[from - 1] as Kind, age: c.age[from - 1], stops: s.filter((x) => x.lap > from) });
  return { from, ...compare(f, code, later(stops), later(real), from, "whole") };
}
/** What the game shows at the flag, from the first lap that can be judged. */
export function played(f: StrategyFile, code: string, stops: Stop[]): Compared {
  const from = opening(f), c = f.cars[code], start = { start: c.tyre[from - 1] as Kind, age: c.age[from - 1] };
  return compare(f, code, { ...start, stops }, { ...realPlan(f, code, from), ...start }, from, "known");
}
export type Compared = { mine: Spread; real: Spread; gain: Spread | null; truth: number; lead: number[] };
/** Two plans with the same luck. `gain` is how many seconds earlier the changed plan ends, where both drive the same number of laps; `lead` is the middle of that at the end of each lap, from the same runs. */
export function compare(f: StrategyFile, code: string, mine: Plan, real: Plan, from: number, sight: Sight, runs = 200): Compared {
  const t0 = f.cars[code].end[from - 1], luck = sight === "whole" ? NOISE.whole : NOISE.known, run = (p: Plan, i: number) => drive(f, code, p, from, t0, f.total, sight, dice(i + 1, f.spread, luck)).end;
  const pairs = Array.from({ length: runs }, (_, i) => [run(mine, i), run(real, i)] as const), ends = pairs.map(([x, y]) => [finish(f, code, x, from), finish(f, code, y, from)] as const);
  const both = ends.flatMap(([x, y]) => (x.laps === y.laps ? [y.time - x.time] : []));
  return {
    mine: spread(ends.map(([x]) => x.place)), real: spread(ends.map(([, y]) => y.place)), truth: finish(f, code, f.cars[code].end, 0).place,
    gain: both.length > runs / 2 ? { low: quantile(both, 0.1), mid: quantile(both, 0.5), high: quantile(both, 0.9) } : null,
    lead: pairs[0][0].map((_, k) => quantile(pairs.map(([x, y]) => y[k] - x[k]), 0.5)),
  };
}
export const finishers = (f: StrategyFile) => Object.keys(f.cars).filter((c) => f.cars[c].end.length >= f.total - 3).sort((a, b) => finish(f, a, f.cars[a].end, 0).place - finish(f, b, f.cars[b].end, 0).place);

/* The game */
/** The first lap after which pace can be judged. */
export const opening = (f: StrategyFile) => f.known.findIndex(Boolean) + 1;
export type Near = { code: string; place: number; gap: number; tyre: string; age: number; stops: number; me: boolean };
export type View = {
  lap: number; left: number; place: number; cars: Near[]; tyre: Kind; age: number; last: number; state: string; free: boolean; need: { sets: number; kind: boolean }; used: Kind[]; kinds: Kind[]; forced: boolean;
  /** Seconds a stop costs here, and the places it could lead to, from stops and gaps so far. */
  stop: { cost: number; low: number; high: number }; wear: { kind: Kind; cost: number }[];
};
const CHEAPER: Record<string, number> = { v: 0.72, s: 0.8 };
/** Everything the visitor sees at the end of a lap. Nothing that happened after this lap may change it: a test alters the rest of the race and compares. */
export function view(f: StrategyFile, code: string, stops: Stop[], lap: number): View {
  const from = opening(f), c = f.cars[code], start = { start: c.tyre[from - 1] as Kind, age: c.age[from - 1], stops }, t0 = c.end[from - 1];
  const run: Run | null = lap > from ? drive(f, code, start, from, t0, lap, "known") : null, t = run ? run.end[run.end.length - 1] : t0, before = historyOf(f, code, from);
  const now = stops.find((s) => s.lap === lap), tyre = now ? now.kind : run ? run.tyre[run.tyre.length - 1] : start.start, age = now ? 0 : run ? run.age[run.age.length - 1] : start.age;
  const cars = Object.entries(f.cars).filter(([x, y]) => x !== code && y.end[lap - 1] !== undefined).map(([x, y]) => ({ code: x, gap: y.end[lap - 1] - t, tyre: y.tyre[lap - 1], age: y.age[lap - 1], stops: y.visits.filter((v) => v.kind === "stop" && v.lap <= lap).length, me: false }));
  cars.push({ code, gap: 0, tyre, age, stops: stops.filter((s) => !s.free).length + c.visits.filter((v) => v.kind === "stop" && v.lap < from).length, me: true });
  cars.sort((a, b) => a.gap - b.gap);
  let k = lap - 1;
  while (k > 0 && !f.known[k]) k--;
  const j = f.known[k]!, state = f.states[lap - 1], cost = (j.stop[0] + j.stop[1]) * (CHEAPER[state] ?? 1), after = (extra: number) => 1 + cars.filter((x) => !x.me && x.gap < cost + extra).length;
  const need = needs(f, before, stops), left = f.total - lap, wet = !f.dry;
  return {
    lap, left, place: placeAt(f, code, lap, t), cars: cars.map((x, i) => ({ ...x, place: i + 1 })), tyre, age, last: run ? t - (run.end[run.end.length - 2] ?? t0) : c.end[from - 1] - (c.end[from - 2] ?? 0), state,
    free: state === "r" && !now, need, used: [...before.kinds, ...stops.map((s) => s.kind)],
    kinds: wet ? (["I", "W"] as Kind[]).filter((x) => x === "I" || x in j.kinds) : ["S", "M", "H"], // a full wet tyre only once its pace could be judged
    // Two laps for each change that the rules still ask for: after that, only a stop is offered.
    forced: need.sets > 0 && left <= 2 * need.sets + 1, stop: { cost, low: after(-3), high: after(3) },
    wear: (Object.entries(j.kinds) as [Kind, [number, number]][]).filter(([x]) => (wet ? "IW" : DRY).includes(x)).map(([kind, [, w]]) => ({ kind, cost: w })),
  };
}
/** Which tyres may be put on now, so that the plan can still become legal. */
export function allowed(v: View): Kind[] {
  const n = v.need;
  return n.kind && n.sets <= 1 && v.left <= 6 ? v.kinds.filter((k) => !v.used.includes(k)) : v.kinds;
}
/** Laps on which something happens that a strategist would want to look at: the next flag, or the end. */
export function nextMoment(f: StrategyFile, lap: number, most: number): number {
  for (let n = lap + 1; n < Math.min(f.total, lap + most); n++) if (f.states[n - 1] !== f.states[n - 2] && "svr".includes(f.states[n - 1])) return n;
  return Math.min(f.total, lap + most);
}
export { drive, finish, realPlan };
