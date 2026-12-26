const ease = (x: number) => (x <= 0 ? 0 : x >= 1 ? 1 : x * x * (3 - 2 * x));
export const smooth = ease;

/** The outline as pieces that can bend: every piece keeps its length while the line unrolls from the start line. */
export class Track {
  readonly n: number;
  private turn: Float64Array;
  private piece: Float64Array;
  readonly length: number;

  constructor(flat: number[], n = 400) {
    const m = flat.length / 2;
    const at = (i: number, k: number) => flat[(i % m) * 2 + k];
    this.n = n;
    this.turn = new Float64Array(n);
    this.piece = new Float64Array(n);
    let total = 0, before = 0;
    for (let i = 0; i < n; i++) {
      const a = (i * m) / n, b = ((i + 1) * m) / n;
      const p = (v: number, k: number) => at(Math.floor(v), k) + (at(Math.floor(v) + 1, k) - at(Math.floor(v), k)) * (v - Math.floor(v));
      const dx = p(b, 0) - p(a, 0), dy = p(a, 1) - p(b, 1); // the screen's y axis points down
      let h = Math.atan2(dy, dx);
      if (i) h += Math.round((before - h) / (2 * Math.PI)) * 2 * Math.PI;
      this.turn[i] = before = h;
      total += this.piece[i] = Math.hypot(dx, dy);
    }
    this.length = total;
  }

  /** n + 1 points. `open` 0 is the circuit, 1 is a straight line of the same length; the start line lets go first. */
  shape(open: number): Float64Array {
    const out = new Float64Array((this.n + 1) * 2);
    let x = 0, y = 0;
    for (let i = 0; i < this.n; i++) {
      const bend = this.turn[i] * (1 - ease(open * 1.5 - (0.5 * i) / this.n));
      x += this.piece[i] * Math.cos(bend);
      y += this.piece[i] * Math.sin(bend);
      out[(i + 1) * 2] = x;
      out[(i + 1) * 2 + 1] = y;
    }
    return out;
  }
}

/** The corner a visitor is pointing at, if any is close. */
export function nearestCorner(corners: { name: string; at: number }[], share: number, within = 0.015): string | null {
  let best: { name: string; at: number } | null = null;
  for (const c of corners) if (Math.abs(c.at - share) <= within && (!best || Math.abs(c.at - share) < Math.abs(best.at - share))) best = c;
  return best?.name ?? null;
}
