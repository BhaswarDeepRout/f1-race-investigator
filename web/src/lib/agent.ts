/** The agent behind "why is this car slow?". Two small networks, learned in Python: one names the cause from the checks opened so far, the other picks the next check. */
export type Layer = { w: number[]; b: number[] };
export type Brain = { checks: Record<string, number>; causes: string[]; opening: number; hidden: number; namer: Layer[]; picker: Layer[] };
export type Reading = { x: number[]; can: number[] };

function through(layers: Layer[], x: Float64Array): Float64Array {
  let v = x;
  layers.forEach(({ w, b }, k) => {
    const n = v.length, out = new Float64Array(b.length);
    for (let i = 0; i < out.length; i++) {
      let s = b[i];
      for (let j = 0; j < n; j++) s += w[i * n + j] * v[j];
      out[i] = k < layers.length - 1 && s < 0 ? 0 : s;
    }
    v = out;
  });
  return v;
}
/** What the agent has seen. A check that is not open, or that cannot be read, is zero everywhere. */
export function state(m: Brain, r: Reading, open: ReadonlySet<number>): Float64Array {
  const sizes = Object.values(m.checks), n = sizes.length, out = new Float64Array(m.opening + 2 * n + sizes.reduce((a, b) => a + b, 0));
  for (let i = 0; i < m.opening; i++) out[i] = r.x[i];
  let at = m.opening;
  sizes.forEach((size, k) => {
    const seen = open.has(k) && r.can[k] ? 1 : 0;
    out[m.opening + k] = open.has(k) ? 1 : 0;
    out[m.opening + n + k] = seen;
    if (seen) for (let i = 0; i < size; i++) out[2 * n + at + i] = r.x[at + i];
    at += size;
  });
  return out;
}
/** The chance of each cause, adding up to one. */
export function chances(m: Brain, r: Reading, open: ReadonlySet<number>): number[] {
  const v = through(m.namer, state(m, r, open)), top = Math.max(...v), e = [...v].map((a) => Math.exp(a - top)), sum = e.reduce((a, b) => a + b, 0);
  return e.map((a) => a / sum);
}
/** The check to open next, or null when the agent stops. */
export function next(m: Brain, r: Reading, open: ReadonlySet<number>): number | null {
  const v = through(m.picker, state(m, r, open)), stop = v.length - 1;
  let best = stop;
  for (let k = 0; k < stop; k++) if (!open.has(k) && v[k] > v[best]) best = k;
  return best === stop ? null : best;
}
/** The agent on its own, from any set of open checks. */
export function investigate(m: Brain, r: Reading, from: Iterable<number> = []): { order: number[]; chances: number[]; cause: number } {
  const open = new Set(from), order: number[] = [];
  for (let k = next(m, r, open); k !== null; k = next(m, r, open)) { open.add(k); order.push(k); }
  const p = chances(m, r, open);
  return { order, chances: p, cause: p.indexOf(Math.max(...p)) };
}
