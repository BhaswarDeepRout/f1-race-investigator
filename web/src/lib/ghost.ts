import type { Trace } from "./data";
import { read } from "./surface";
import { speedOf, timeOf } from "./telemetry";

export type Lap = { speed: Float32Array; when: Float32Array; time: number };

/** A saved lap as speed and time at evenly spaced places. */
export function lapOf(t: Trace, sectors: number[]): Lap {
  const speed = speedOf(t);
  return { speed, when: timeOf(speed, t, sectors), time: t.time };
}
/** Share of the lap driven after so many seconds. */
export function placeAt(l: Lap, t: number): number {
  const w = l.when, n = w.length;
  if (t <= 0) return 0;
  if (t >= w[n - 1]) return 1;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (w[m] <= t) lo = m;
    else hi = m;
  }
  return (lo + (t - w[lo]) / Math.max(w[hi] - w[lo], 1e-9)) / (n - 1);
}
/** What the ghost has lost to you at each place, in seconds. Minus means that the ghost is ahead. */
export const lostBy = (you: Lap, ghost: Lap): Float32Array => you.when.map((x, i) => ghost.when[i] - x);
/** The lead at a moment: the time between both cars at the place the car behind has reached. Plus means that you are ahead. */
export function leadAt(you: Lap, ghost: Lap, t: number): number {
  const a = placeAt(you, t), b = placeAt(ghost, t), u = Math.min(a, b);
  return read(ghost.when, u) - read(you.when, u);
}
