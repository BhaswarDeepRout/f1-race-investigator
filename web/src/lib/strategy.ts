/* A race simulation for one car. All other cars keep the times they really drove, so nobody reacts to the changed plan. The checks in tools/check-strategy.mjs run this same code. */

export type Kind = "S" | "M" | "H" | "I" | "W";
/** Pace and tyres: `pace` on a clear road, `kinds` holds the level of a tyre and its wear for 10 laps, `stop` the seconds lost into and out of the pits. */
export type Judged = { pace: Record<string, number>; kinds: Record<string, [number, number]>; stop: [number, number] };
export type Visit = { lap: number; kind: string; seconds: number | null; at: number; why: string; extra: number; over: number | null };
export type StrategyCar = { team: string; end: number[]; tyre: string; age: number[]; fresh: number[]; visits: Visit[] };
export type StrategyFile = {
  id: string; year: number; event: string; total: number; dry: boolean;
  /** Both dry-weather and wet-weather tyres were used. Then the track decides the pace, and no plan can be simulated. */
  mixed: boolean; rules: { kinds: number; sets: number; words: string } | null;
  /** One letter a lap: g clear, y yellow or slow, v virtual safety car, s safety car, r a lap with part of a red flag stop. */
  states: string; quick: (number | null)[]; passing: [number, number]; spread: number[];
  whole: Judged & { lap: number[]; slow: number[]; miss: number };
  /** What could be judged at the end of each lap, from laps up to that one. */
  known: (null | (Judged & { lap: number; slow: number }))[];
  cars: Record<string, StrategyCar>;
};
/** New tyres after this lap. `free` during a red flag, `extra` seconds for a penalty or a delay that happened. */
export type Stop = { lap: number; kind: Kind; age?: number; free?: boolean; extra?: number };
export type Plan = { start: Kind; age: number; stops: Stop[] };
/** Chance for one run: how far the pace is off, laps, wear, stops and passing. */
export type Dice = { level: number; lap: () => number; wear: number; stop: () => number; pass: () => number };
export type Run = { end: number[]; tyre: Kind[]; age: number[]; from: number };
/** "whole" judges pace from the whole race. "known" uses, on every lap, only laps up to that one. A number fixes the judgement of pace and tyres at that lap. */
export type Sight = "whole" | "known" | number;

/** How much single runs differ, in seconds: less when the whole race is known. Chosen on 2022 and 2023 so that about 8 of 10 real results fall within the range. */
export const NOISE = { whole: { level: 0.08, lap: 0.3, wear: 0.15 }, known: { level: 0.12, lap: 0.25, wear: 0.2 } };
const HELD = 0.7, SAFETY = 0.8, RESTART = 1, CHEAPER = { v: 0.72, s: 0.8 } as Record<string, number>;

export function dice(seed: number, spread: number[], n = NOISE.known): Dice {
  let s = (seed * 2654435761) >>> 0 || 1;
  const u = () => { s ^= s << 13; s >>>= 0; s ^= s >>> 17; s ^= s << 5; s >>>= 0; return s / 4294967296; };
  for (let i = 0; i < 5; i++) u();
  const normal = () => Math.sqrt(-2 * Math.log(Math.max(u(), 1e-12))) * Math.cos(2 * Math.PI * u());
  return { level: normal() * n.level, wear: normal() * n.wear, lap: () => normal() * n.lap, stop: () => spread[Math.floor(u() * spread.length)] ?? 0, pass: u };
}
const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;

/** Pace, tyres and what the lap itself did to everyone, as seen on lap n. */
function seen(f: StrategyFile, code: string, n: number, sight: Sight) {
  const own = (j: Judged) => j.pace[code] ?? mean(Object.values(j.pace)) + 0.5; // too few laps to judge: a little slower than the middle
  if (sight === "known") {
    let k = Math.min(n, f.known.length) - 1;
    while (k > 0 && !f.known[k]) k--;
    const j = f.known[k];
    return j && { ...j, level: own(j) + j.lap, slow: k === n - 1 ? j.slow : 0 };
  }
  const w = f.whole;
  if (sight === "whole") return { ...w, level: own(w) + w.lap[n - 1], slow: w.slow[n - 1] };
  let k = sight - 1;
  while (k > 0 && !f.known[k]) k--;
  const j = f.known[k];
  if (!j) return null;
  // Judged before the stop. Only what the track did to everyone later is taken from the race as it happened.
  const both = Object.keys(j.pace).filter((c) => c in w.pace), shift = mean(both.map((c) => w.pace[c] - j.pace[c]));
  return { ...j, level: own(j) + shift + w.lap[n - 1], slow: w.slow[n - 1] };
}

/** Drive from the end of lap `from` (at time `t0`) to the end of lap `upto`. Without dice the most likely run comes out. */
export function drive(f: StrategyFile, code: string, plan: Plan, from: number, t0: number, upto = f.total, sight: Sight = "whole", d: Dice | null = null): Run {
  const others = Object.entries(f.cars).filter(([c]) => c !== code).map(([, x]) => ({ x, pits: new Set(x.visits.flatMap((v) => [v.lap, v.lap + 1])) }));
  const stops = new Map(plan.stops.map((s) => [s.lap, s]));
  let kind = plan.start, age = plan.age, t = t0, out: Stop | null = null;
  const run: Run = { end: [], tyre: [], age: [], from };
  /** Without dice: the chance of still being stuck behind a car, lap after lap. The car gets by when that falls below one half. */
  const stuck = new Map<StrategyCar, number>();
  const last = stops.get(from);
  if (last) { kind = last.kind; age = (last.age ?? 1) - 1; out = last; }
  for (let n = from + 1; n <= upto; n++) {
    age++;
    const j = seen(f, code, n, sight), state = f.states[n - 1], into = stops.get(n), began = t;
    if (!j) break;
    // The other cars on this lap: those that began it ahead, the nearest first, and those that began it behind and stay on the road.
    const road = others.map(({ x, pits }) => ({ x, was: n === 1 ? Infinity : x.end[n - 2], now: x.end[n - 1], pits: pits.has(n) })).filter((o) => o.now !== undefined);
    const ahead = road.filter((o) => o.was < began).sort((a, b) => b.was - a.was), behind = road.filter((o) => o.was >= began && !o.pits).map((o) => o.now);
    /** Just behind a car, but never behind one that began the lap further back: nobody is passed by being held up. */
    const tuck = (now: number, gap: number) => now + Math.min(gap, (Math.min(...behind.filter((x) => x > now)) - now) / 2);
    if (state === "r") {
      t = ahead.length ? tuck(Math.max(...ahead.map((o) => o.now)), RESTART) : Math.min(...road.map((o) => o.now)) - RESTART;
    } else {
      const [base, wear] = j.kinds[kind] ?? [0, 0], cost = CHEAPER[state] ?? 1, pitIn = into && !into.free ? into : null, pitOut = out && !out.free ? out : null;
      // The lap on a clear road. A car in front costs time only by holding this one up, below. Passing was learned from the same clear lap.
      let lap = state === "s" && f.quick[n - 1] !== null ? f.quick[n - 1]! : j.level + base + Math.max(0, wear * (1 + (d?.wear ?? 0))) * (age / 10) + (state === "g" ? 0 : j.slow) + (d ? d.level + d.lap() : 0);
      // A slow stop costs its time on the lap that holds the pit box: before the finish line, as at Monaco, or after it.
      const boxFirst = j.stop[0] > j.stop[1], slowly = (s: Stop) => (s.extra ?? 0) + (d ? d.stop() : 0);
      if (pitIn) lap += j.stop[0] * cost + (boxFirst ? slowly(pitIn) : 0);
      if (pitOut) lap += j.stop[1] * cost + (boxFirst ? 0 : slowly(pitOut));
      t = began + lap;
      if (state === "s") {
        for (const o of ahead) if (!o.pits && t < o.now + 0.01) t = tuck(o.now, SAFETY);
      } else if (!pitIn && !pitOut) {
        for (const o of ahead) {
          if (o.pits || t >= o.now + 0.3) continue;
          const edge = Math.min(3, Math.max(-2, o.now - o.was - lap)), chance = state === "v" ? 0 : 1 / (1 + Math.exp(-(f.passing[0] + f.passing[1] * edge)));
          stuck.set(o.x, (stuck.get(o.x) ?? 1) * (1 - chance));
          if (d ? d.pass() < chance : stuck.get(o.x)! < 0.5) continue;
          t = tuck(o.now, HELD);
          break;
        }
      }
      // Behind a safety car nobody may pass, so the car also stays in front of those that began the lap behind it.
      if ("sv".includes(state) && !pitIn && !pitOut && behind.length) {
        const front = Math.max(-Infinity, ...ahead.filter((o) => !o.pits).map((o) => o.now)), next = Math.min(...behind);
        if (t > next && next > front) t = Math.max(next - 0.1, front === -Infinity ? next - 0.2 : (front + next) / 2);
      }
    }
    run.end.push(t);
    run.tyre.push(kind);
    run.age.push(age);
    out = into ?? null;
    if (into) { kind = into.kind; age = (into.age ?? 1) - 1; }
  }
  return run;
}

/** Place on the road when a car ends lap n at time t: one more than the cars that ended that lap earlier. */
export const placeAt = (f: StrategyFile, code: string, n: number, t: number) => 1 + Object.entries(f.cars).filter(([c, x]) => c !== code && x.end[n - 1] !== undefined && x.end[n - 1] < t).length;

/** Place at the flag. Everyone stops at the first line after the winner has finished; more laps come first, then the earlier time. */
export function finish(f: StrategyFile, code: string, end: number[], from: number): { place: number; time: number; laps: number } {
  const others = Object.entries(f.cars).filter(([c]) => c !== code).map(([, x]) => x), mine = from + end.length >= f.total ? end[f.total - from - 1] : Infinity;
  const won = Math.min(mine, ...others.map((x) => x.end[f.total - 1] ?? Infinity));
  let k = end.findIndex((t) => t >= won - 1e-6);
  if (k < 0) k = end.length - 1;
  const laps = from + k + 1, time = end[k];
  return { laps, time, place: 1 + others.filter((x) => x.end.length > laps || (x.end.length === laps && x.end[laps - 1] < time)).length };
}

/** The plan that a car really drove from the end of lap `from`, with its penalties and delays. */
export function realPlan(f: StrategyFile, code: string, from: number): Plan {
  const c = f.cars[code], stops: Stop[] = [];
  for (let n = Math.max(1, from); n < c.end.length; n++) {
    const v = c.visits.find((x) => x.lap === n), fresh = c.fresh.includes(n + 1) || (v?.kind === "stop");
    if (!v && !fresh) continue;
    if (v && !fresh && v.kind !== "red flag") { if (v.kind === "no tyre change") stops.push({ lap: n, kind: c.tyre[n] as Kind, age: c.age[n], extra: 0 }); continue; }
    if (!fresh) continue;
    const free = v ? v.kind === "red flag" : true;
    stops.push({ lap: n, kind: c.tyre[n] as Kind, age: c.age[n], free, extra: free ? 0 : (v?.extra ?? 0) });
  }
  return { start: c.tyre[Math.max(0, from - 1)] as Kind, age: c.age[Math.max(0, from - 1)], stops };
}
export function quantile(v: number[], q: number): number {
  const a = [...v].sort((x, y) => x - y), x = q * (a.length - 1), i = Math.floor(x);
  return a[i] + ((a[i + 1] ?? a[i]) - a[i]) * (x - i);
}
/** Many runs of one plan: places and times at the flag. The same seeds give the same luck to every plan, so plans can be compared. */
export function many(f: StrategyFile, code: string, plan: Plan, from: number, t0: number, runs: number, sight: Sight = "whole") {
  return Array.from({ length: runs }, (_, i) => finish(f, code, drive(f, code, plan, from, t0, f.total, sight, dice(i + 1, f.spread, sight === "whole" ? NOISE.whole : NOISE.known)).end, from));
}
