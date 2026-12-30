import { bytes, type Corner, type Trace } from "./data";
import { fade, onBlack } from "./color";
import { between as mix, clamp, read, Surface, type } from "./surface";

export type Span = { name: string; from: number; to: number };
export type Side = { code: string; last: string; color: string; speed: Float32Array; time: Float32Array; gaps: [number, number][] };

/** Speed in km/h at evenly spaced places around the lap. The file holds 16-bit numbers, low byte first, in steps of 0.1 km/h. */
export function speedOf(t: Pick<Trace, "speed">): Float32Array {
  const raw = bytes(t.speed), out = new Float32Array(raw.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = (raw[2 * i] + 256 * raw[2 * i + 1]) * 0.1;
  return out;
}

/** Time since the start of the lap at the same places: from the speed, and exact at the end of each official sector. */
export function timeOf(speed: Float32Array, t: Trace, sectors: number[]): Float32Array {
  const n = speed.length, raw = new Float64Array(n);
  for (let i = 1; i < n; i++) raw[i] = raw[i - 1] + 2 / (Math.max(speed[i], 20) + Math.max(speed[i - 1], 20));
  const at = t.splits ? [0, ...sectors, 1] : [0, 1], real = t.splits ? [0, ...t.splits, t.time] : [0, t.time], from = at.map((s) => read(raw, s));
  const out = new Float32Array(n);
  for (let i = 0, k = 0; i < n; i++) {
    while (k < at.length - 2 && raw[i] > from[k + 1]) k++;
    out[i] = real[k] + ((raw[i] - from[k]) / (from[k + 1] - from[k])) * (real[k + 1] - real[k]);
  }
  return out;
}

/** Groups of neighbouring corners to zoom into, cut where the straights are longest. */
export function cornerGroups(corners: Corner[]): Span[] {
  const n = corners.length, groups = clamp(Math.round(n / 3), 3, 6), cuts: number[] = [];
  const gaps = corners.slice(1).map((c, i) => ({ after: i + 1, gap: c.at - corners[i].at })).sort((a, b) => b.gap - a.gap);
  for (const g of gaps) {
    if (cuts.length === groups - 1) break;
    const all = [0, ...cuts, g.after, n].sort((a, b) => a - b);
    if (all.every((x, i) => !i || x - all[i - 1] >= 2)) cuts.push(g.after);
  }
  const edge = [0, ...cuts.sort((a, b) => a - b), n];
  return edge.slice(1).map((end, i) => {
    const q = corners.slice(edge[i], end), a = q[0], b = q[q.length - 1];
    const before = corners[edge[i] - 1]?.at ?? 0, after = corners[end]?.at ?? 1;
    const name = q.length === 1 ? `Turn ${a.name}` : `Turns ${a.name} ${q.length === 2 ? "and" : "to"} ${b.name}`;
    return { name, from: Math.max(0, a.at - Math.min(0.05, (a.at - before) * 0.8)), to: Math.min(1, b.at + Math.min(0.045, (after - b.at) * 0.8)) };
  });
}

/** Two laps on one chart: speed, who is faster, and the time lost so far. `a` is the quicker lap. */
export class TelemetryChart {
  private s: Surface;
  private z: [number, number] = [0, 1];
  private to: [number, number] = [0, 1];
  private frame = 0;
  private lost = new Float32Array(2);
  /** 1 while the second lap still lies beside the first, 0 when it has slid over it. */
  private apart = 0;
  private met = false;
  hover: number | null = null;
  motion = true;

  constructor(canvas: HTMLCanvasElement, private corners: Corner[], private a: Side, private b: Side) {
    this.s = new Surface(canvas, () => this.paint(), (seen) => { if (seen && !this.met) { this.met = true; this.slide(); } });
    this.set(a, b);
  }
  destroy() {
    cancelAnimationFrame(this.frame);
    this.s.destroy();
  }
  set(a: Side, b: Side) {
    this.a = a;
    this.b = b;
    this.lost = a.time.map((x, i) => b.time[i] - x);
    this.slide();
    this.paint();
  }
  /** The second lap slides over the first one and settles there. */
  private slide() {
    if (!this.motion || !this.s?.seen) return;
    this.apart = 1;
    if (!this.frame) this.glide();
  }
  zoom(span: Span | null) {
    this.to = span ? [span.from, span.to] : [0, 1];
    this.hover = null;
    if (!this.motion) this.z = this.to;
    if (!this.frame) this.glide();
  }
  private glide = () => {
    let moving = false;
    for (const i of [0, 1]) {
      const d = this.to[i] - this.z[i];
      if (Math.abs(d) > 0.0005 && this.motion) {
        this.z[i] += d * 0.16;
        moving = true;
      } else this.z[i] = this.to[i];
    }
    this.apart = this.motion && this.apart > 0.004 ? this.apart * 0.9 : 0;
    moving ||= this.apart > 0;
    this.paint();
    this.frame = moving ? requestAnimationFrame(this.glide) : 0;
  };
  private get side(): [number, number] {
    return this.s.w < 720 ? [34, 70] : [48, 92];
  }
  /** Move the marker to a point on the page, or take it away. */
  point(clientX: number | null) {
    if (clientX === null) this.hover = null;
    else {
      const [l, r] = this.side, s = (clientX - this.s.canvas.getBoundingClientRect().left - l) / (this.s.w - l - r);
      this.hover = s < 0 || s > 1 ? null : mix(this.z[0], this.z[1], s);
    }
    this.paint();
    return this.hover;
  }
  step(by: number) {
    const w = this.z[1] - this.z[0];
    this.hover = clamp((this.hover ?? this.z[0]) + by * w, this.z[0], this.z[1]);
    this.paint();
    return this.hover;
  }
  /** Speeds and gap at a place, for the words beside the chart. */
  at(u: number) {
    return { a: read(this.a.speed, u), b: read(this.b.speed, u), gap: read(this.lost, u) };
  }

  private paint() {
    const { c, w, h } = this.s;
    if (!w) return;
    const { a: A, b: B, z, corners } = this, phone = w < 720, [L, R] = this.side, W = w - L - R;
    const X = (u: number) => L + ((u - z[0]) / (z[1] - z[0])) * W, U = (x: number) => mix(z[0], z[1], x / W);
    const y0 = 26, y1 = h * 0.55, e0 = y1 + 58, e1 = e0 + h * 0.14, em = (e0 + e1) / 2, d0 = e1 + 40, d1 = h - 10;
    let lo = 1e9, hi = 0, most = 8, g0 = 0, g1 = 0;
    for (let i = 0; i <= 300; i++) {
      const u = mix(z[0], z[1], i / 300), a = read(A.speed, u), b = read(B.speed, u), g = read(this.lost, u);
      lo = Math.min(lo, a, b); hi = Math.max(hi, a, b);
      if (![A, B].some((s) => s.gaps.some(([p, q]) => u >= p && u <= q))) most = Math.max(most, Math.abs(a - b));
      g0 = Math.min(g0, g); g1 = Math.max(g1, g);
    }
    lo = Math.max(0, lo - 12);
    hi += 8;
    const room = Math.max(g1 - g0, 0.1);
    const Y = (v: number) => y1 - ((v - lo) / (hi - lo)) * (y1 - y0), G = (v: number) => d1 - ((v - g0 + room * 0.08) / (room * 1.16)) * (d1 - d0);
    c.clearRect(0, 0, w, h);
    c.lineWidth = 1;
    c.textBaseline = "alphabetic";
    type(c, 13, 600);
    const every = hi - lo > 160 ? 50 : hi - lo > 60 ? 25 : 10;
    for (let v = Math.ceil(lo / every) * every; v < hi; v += every) {
      const y = Math.round(Y(v)) + 0.5;
      c.strokeStyle = "#242429";
      c.beginPath();
      c.moveTo(L, y);
      c.lineTo(L + W, y);
      c.stroke();
      c.fillStyle = "#a3a1a6";
      c.fillText(String(v), 0, y + 4);
    }
    c.fillStyle = "#a3a1a6";
    c.fillText("km/h", 0, 14);
    c.textAlign = "center";
    let lx = -50;
    for (const q of corners) {
      const x = X(q.at);
      if (x < L || x > L + W) continue;
      c.strokeStyle = "#2c2c32";
      c.beginPath();
      c.moveTo(x, y0);
      c.lineTo(x, d1);
      c.stroke();
      if (x - lx > 18) {
        c.fillStyle = "#d6d3d5";
        type(c, 15, 750);
        c.fillText(q.name, x, y1 + 22);
        lx = x;
      }
    }
    c.textAlign = "left";
    c.save();
    c.beginPath();
    c.rect(L, 0, W, h);
    c.clip();
    const n = Math.round(W);
    const missing = (s: Side, u: number) => s.gaps.some(([p, q]) => u >= p && u <= q);
    let holes = false;
    for (let i = 0; i < n; i += 2) {
      const u = U(i);
      if (missing(A, u) || missing(B, u)) {
        // Nobody knows who was faster here, so nothing is claimed.
        holes = true;
        if (i % 6 === 0) {
          c.fillStyle = "#3a3a42";
          c.fillRect(L + i, em - 7, 1, 14);
        }
        continue;
      }
      const a = read(A.speed, u), b = read(B.speed, u), ya = Y(a), yb = Y(b), who = a > b ? A : B, q = (((a - b) / most) * (e1 - e0)) / 2;
      c.fillStyle = fade(who.color, 0.28);
      c.fillRect(L + i, Math.min(ya, yb), 2, Math.abs(ya - yb));
      c.fillStyle = who.color;
      c.fillRect(L + i, q > 0 ? em - q : em, 2, Math.abs(q));
    }
    c.lineJoin = "round";
    c.lineWidth = 1.4;
    for (const s of [B, A]) {
      c.save();
      if (s === B) c.translate(this.apart * W * 0.22, 0);
      c.strokeStyle = s.color;
      let real = !missing(s, U(0));
      c.beginPath();
      for (let i = 0; i <= n; i++) {
        const y = Y(read(s.speed, U(i))), now = !missing(s, U(i));
        if (!i) c.moveTo(L, y);
        else c.lineTo(L + i, y);
        if (now !== real || i === n) {
          // Where a reading is missing, the source drew a straight line. It is shown, but faded.
          c.globalAlpha = real ? 1 : 0.38;
          c.stroke();
          c.beginPath();
          c.moveTo(L + i, y);
          real = now;
        }
      }
      c.restore();
    }
    c.beginPath();
    c.moveTo(L, G(0));
    for (let i = 0; i <= n; i++) c.lineTo(L + i, G(read(this.lost, U(i))));
    c.lineTo(L + W, G(0));
    const red = c.createLinearGradient(0, d0, 0, d1);
    red.addColorStop(0, "rgba(225,6,0,.75)");
    red.addColorStop(1, "rgba(225,6,0,.08)");
    c.fillStyle = red;
    c.fill();
    c.beginPath();
    for (let i = 0; i <= n; i++) {
      const y = G(read(this.lost, U(i)));
      if (i) c.lineTo(L + i, y);
      else c.moveTo(L, y);
    }
    c.strokeStyle = "#ff4a38";
    c.lineWidth = 1.8;
    c.stroke();
    if (g0 < -0.005) {
      const y = Math.round(G(0)) + 0.5;
      c.strokeStyle = "#a3a1a6";
      c.lineWidth = 1;
      c.beginPath();
      c.moveTo(L, y);
      c.lineTo(L + W, y);
      c.stroke();
    }
    c.restore();
    const signed = (v: number, d = 2) => (v < -0.5 * 10 ** -d ? "−" : "+") + Math.abs(v).toFixed(d);
    const end = read(this.lost, z[1]), here = end - read(this.lost, z[0]);
    type(c, phone ? 17 : 22, 850);
    c.fillStyle = "#fff";
    c.fillText(`${signed(end, Math.abs(end) < 0.1 ? 3 : 2)} s`, L + W + 8, clamp(G(end) + 6, d0 + 6, d1));
    type(c, 13, 600);
    c.fillStyle = "#c4c1c6";
    const part = z[1] - z[0] < 0.98;
    c.fillText(part ? `Time ${B.last} has lost so far (in these corners ${signed(here)} s)` : `Time ${B.last} has lost so far`, L, d0 - 12);
    c.fillText(`Who is faster, by up to ${Math.round(most)} km/h${holes ? (phone ? " (grey: no reading)" : ". Grey marks: no speed reading there") : ""}`, L, e0 - 8);
    type(c, 15, 800);
    c.fillStyle = onBlack(A.color);
    c.fillText(A.code, L + W + 8, em - 6);
    c.fillStyle = onBlack(B.color);
    c.fillText(B.code, L + W + 8, em + 18);
    if (this.hover === null) return;
    const u = this.hover, x = X(u), { a, b, gap } = this.at(u);
    c.strokeStyle = "#fff";
    c.lineWidth = 1;
    c.beginPath();
    c.moveTo(x, y0);
    c.lineTo(x, d1);
    c.stroke();
    for (const [v, s] of [[a, A], [b, B]] as const) {
      c.fillStyle = s.color;
      c.beginPath();
      c.arc(x, Y(v), 4.5, 0, 7);
      c.fill();
    }
    const wide = 138, bx = x + wide + 14 > L + W ? x - wide - 12 : x + 12;
    c.fillStyle = "#f7f5f4";
    c.fillRect(bx, y0 + 4, wide, 68);
    type(c, 15, 750);
    [[A, a], [B, b]].forEach(([s, v], i) => {
      const side = s as Side, y = y0 + 25 + i * 20;
      c.fillStyle = side.color;
      c.fillRect(bx + 10, y - 9, 12, 8);
      c.strokeStyle = "#0a0a0b";
      c.lineWidth = 1;
      c.strokeRect(bx + 10.5, y - 8.5, 11, 7);
      c.fillStyle = "#0a0a0b";
      c.fillText(`${side.code} ${Math.round(v as number)} km/h`, bx + 28, y);
    });
    c.fillStyle = "#0a0a0b";
    c.fillText(`Gap ${signed(gap)} s`, bx + 10, y0 + 65);
  }
}
