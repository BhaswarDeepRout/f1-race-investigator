/** What a slow lap looks like, read by a small decision tree that was learned in Python from artificial faults. It asks one question at a time, and every question opens a check. */
export type Node = { f: number; t: number; l: number; r: number; v: number[] };
/** `limit`: how sure it must be to say anything. `start`: the checks that read the timing facts, open from the beginning. `kinds`: which cause each value of a node belongs to. */
export type Brain = { limit: number; start: number[]; checks: Record<string, number>; causes: string[]; opening: number; kinds: number[]; nodes: Node[] };
/** `out`: what is never said about this lap, because the timing data can show it or rules it out. */
export type Reading = { x: number[]; can: number[]; out: number[] };
export const UNSURE = "not enough evidence";

/** Which check a column belongs to. Null for what is known before any check. */
function checkOf(m: Brain, column: number): number | null {
  const sizes = Object.values(m.checks);
  let k = column - m.opening;
  if (k < 0) return null;
  for (let i = 0; i < sizes.length; i++) { if (k < sizes[i]) return i; k -= sizes[i]; }
  return k;
}
/** Follows the questions as far as the open checks allow. `ask` is the check that the next question needs, or null at the end. */
function walk(m: Brain, r: Reading, open: ReadonlySet<number>): { node: Node; ask: number | null } {
  const width = r.x.length;
  let node = m.nodes[0];
  while (node.f >= 0) {
    const check = checkOf(m, node.f);
    if (check !== null && !open.has(check)) return { node, ask: check };
    const v = node.f >= width ? r.can[node.f - width] : check === null || r.can[check] ? r.x[node.f] : 0;
    node = m.nodes[Math.fround(v) <= node.t ? node.l : node.r];
  }
  return { node, ask: null };
}
/** How often each kind of artificial fault was in the same place of the tree, without what is never said. Adds up to one. */
export function chances(m: Brain, r: Reading, open: ReadonlySet<number>): number[] {
  const out = m.causes.map(() => 0), { v } = walk(m, r, open).node;
  m.kinds.forEach((k, i) => { if (!r.out.includes(k)) out[k] = v[i]; });
  const sum = out.reduce((a, b) => a + b, 0);
  if (!sum) out[m.causes.indexOf(UNSURE)] = 1;
  return out.map((a) => (sum ? a / sum : a));
}
/** The kind of fault that the lap looks most like, or "not enough evidence" below the certainty limit. */
export function answer(m: Brain, p: number[]): number {
  const top = p.indexOf(Math.max(...p));
  return p[top] >= m.limit ? top : m.causes.indexOf(UNSURE);
}
/** The check that the next question needs, or null when there is none. */
export const next = (m: Brain, r: Reading, open: ReadonlySet<number>): number | null => walk(m, r, open).ask;
/** All questions, from any set of open checks. */
export function investigate(m: Brain, r: Reading, from: Iterable<number> = m.start): { order: number[]; chances: number[]; answer: number } {
  const open = new Set(from), order: number[] = [];
  for (let k = next(m, r, open); k !== null; k = next(m, r, open)) { open.add(k); order.push(k); }
  const p = chances(m, r, open);
  return { order, chances: p, answer: answer(m, p) };
}
