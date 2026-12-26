import type { Corner } from "./data";
import { between as mix, clamp, Surface, type } from "./surface";
import { smooth, Track } from "./track";

export type Lap = { points: number[]; corners: Corner[]; speed: ArrayLike<number>; length: number; time: number };
export const OPEN_MS = 1200;
const GROW_MS = 800;

const box = (p: Float64Array) => {
  let a = 1e9, b = -1e9, c = 1e9, d = -1e9;
  for (let i = 0; i < p.length; i += 2) {
    a = Math.min(a, p[i]); b = Math.max(b, p[i]);
    c = Math.min(c, p[i + 1]); d = Math.max(d, p[i + 1]);
  }
  return { x: (a + b) / 2, y: (c + d) / 2, w: b - a, h: d - c };
};
type RGB = [number, number, number];
const STOPS: [number, RGB][] = [[0, [58, 6, 4]], [0.35, [140, 8, 3]], [0.7, [225, 6, 0]], [0.9, [255, 74, 52]], [1, [255, 232, 226]]];
/** Dark red where the car is slow, bright red to white where it is fast. */
const heat = (k: number): RGB => {
  let i = 1;
  while (i < 4 && k > STOPS[i][0]) i++;
  const [ka, a] = STOPS[i - 1], [kb, b] = STOPS[i], u = clamp((k - ka) / (kb - ka), 0, 1);
  return [0, 1, 2].map((j) => Math.round(mix(a[j], b[j], u))) as RGB;
};
const css = (c: RGB, dim = 1) => `rgb(${Math.round(c[0] * dim)},${Math.round(c[1] * dim)},${Math.round(c[2] * dim)})`;

/** The circuit as a wall whose height is the car's speed. It turns, and it unrolls into the speed chart. */
export class Wall {
  private s: Surface;
  private n = 0;
  /** Average milliseconds of drawing a frame. */
  private effort = 0;
  /** Set once the device has shown that it is slow. */
  private light = false;
  private track!: Track;
  private lap: Lap | null = null;
  private v: number[] = [];
  private top = 1;
  private low = 0;
  private base: [RGB, RGB, string][] = [];
  private round: ReturnType<typeof box> | null = null;
  private flat: { open: number; p: Float64Array; b: ReturnType<typeof box> } | null = null;
  private open = 0;
  private goal = 0;
  private yaw = -0.42;
  private grown = 0;
  private frame = 0;
  private last = 0;
  private hold = 0;
  private drag: { x: number; yaw: number } | null = null;
  /** Place of the marker on the lap, 0 to 1. */
  at = 0;
  motion = true;
  /** Where the circuit sits: beside the title on a wide page, or in the middle. */
  centred = false;
  onSpeed: (speed: number, place: number) => void = () => {};

  constructor(canvas: HTMLCanvasElement) {
    this.s = new Surface(canvas, () => this.paint(), (seen) => seen && this.wake());
    canvas.addEventListener("pointerdown", this.down);
    canvas.addEventListener("pointermove", this.moved);
    addEventListener("pointerup", this.up);
  }

  destroy() {
    cancelAnimationFrame(this.frame);
    this.s.destroy();
    this.s.canvas.removeEventListener("pointerdown", this.down);
    this.s.canvas.removeEventListener("pointermove", this.moved);
    removeEventListener("pointerup", this.up);
  }

  set(lap: Lap, grow = true) {
    this.lap = lap;
    this.build(this.n || (innerWidth < 720 ? 220 : 300));
    this.grown = grow && this.motion ? 0 : 1;
    this.s.fit();
    this.wake();
  }

  /** Cut the wall into n pieces. */
  private build(n: number) {
    const lap = this.lap!;
    this.n = n;
    this.effort = 0;
    this.track = new Track(lap.points, this.n);
    const m = lap.speed.length;
    this.v = Array.from({ length: this.n + 1 }, (_, i) => {
      const x = (i / this.n) * (m - 1), k = Math.min(Math.floor(x), m - 2);
      return lap.speed[k] + (lap.speed[k + 1] - lap.speed[k]) * (x - k);
    });
    this.top = Math.max(...this.v);
    this.low = Math.min(...this.v);
    this.base = this.v.map((v) => {
      const u = (v - this.low) / (this.top - this.low);
      return [heat(u * 0.32), heat(u * 0.86), css(heat(0.55 + u * 0.45))];
    });
    this.flat = this.round = null;
  }

  unroll(open: boolean) {
    this.goal = open ? 1 : 0;
    if (!this.motion) this.open = this.goal;
    this.wake();
  }

  /** Ends a movement at once. Returns whether there was one. */
  skip(): boolean {
    if (this.open === this.goal && this.grown >= 1) return false;
    this.open = this.goal;
    this.grown = 1;
    this.paint();
    return true;
  }

  /** Move the marker by hand. It then waits a moment before it drives on. */
  move(place: number) {
    this.at = clamp(place, 0, 0.9999);
    this.hold = performance.now() + 2500;
    if (!this.running) this.paint();
  }

  turn(by: number) {
    this.yaw += by;
    if (!this.running) this.paint();
  }

  get opened() {
    return this.goal === 1;
  }
  speedAt(place: number) {
    const x = (((place % 1) + 1) % 1) * this.n, i = Math.floor(x);
    return mix(this.v[i], this.v[i + 1], x - i);
  }
  private get running() {
    return this.motion && this.s.seen;
  }
  private down = (e: PointerEvent) => {
    if (this.skip()) return;
    this.drag = { x: e.clientX, yaw: this.yaw };
    if (this.goal) this.point(e);
  };
  private moved = (e: PointerEvent) => {
    if (this.goal) this.point(e);
    else if (this.drag) {
      this.yaw = this.drag.yaw + (e.clientX - this.drag.x) * 0.006;
      if (!this.running) this.paint();
    }
  };
  private up = () => { this.drag = null; };
  private point(e: PointerEvent) {
    const side = this.side(), r = this.s.canvas.getBoundingClientRect();
    this.move((e.clientX - r.left - side) / (this.s.w - side * 2));
  }
  private side() {
    return Math.max(this.s.w * 0.08, 32) / 2;
  }

  private wake() {
    if (this.frame || !this.lap) return;
    this.last = 0;
    this.frame = requestAnimationFrame(this.tick);
  }
  private tick = (t: number) => {
    this.frame = 0;
    const ms = this.last ? t - this.last : 16, dt = Math.min(50, ms) / 1000;
    if (this.last) this.s.pace(ms);
    this.last = t;
    this.grown = Math.min(1, this.grown + (dt * 1000) / GROW_MS);
    const step = (dt * 1000) / OPEN_MS;
    if (this.open !== this.goal) this.open = this.goal > this.open ? Math.min(1, this.open + step) : Math.max(0, this.open - step);
    if (this.motion) {
      if (!this.drag && !this.goal) this.yaw += dt * 0.05 * Math.cos(t / 9000);
      // The marker drives the lap at two and a half times real speed.
      if (t > this.hold && this.lap) this.at = (this.at + ((this.speedAt(this.at) / 3.6) * dt * 2.5) / this.lap.length) % 1;
    }
    const began = performance.now();
    this.paint();
    this.effort = this.effort ? this.effort * 0.94 + (performance.now() - began) * 0.06 : 4;
    // On a slow device the wall is cut into fewer pieces, which looks almost the same.
    if (this.effort > 8 && this.n > 120) {
      this.light = true;
      this.build(Math.max(120, Math.round(this.n * 0.7)));
    }
    if (this.running || (this.s.seen && (this.open !== this.goal || this.grown < 1))) this.frame = requestAnimationFrame(this.tick);
  };

  private paint() {
    const { c, w, h } = this.s, lap = this.lap;
    if (!lap || !w) return;
    const n = this.n, v = this.v, top = this.top, phone = w < 720, k = smooth(this.open);
    if (this.flat?.open !== this.open) {
      const p = this.track.shape(this.open);
      this.flat = { open: this.open, p, b: box(p) };
    }
    const { p, b } = this.flat;
    const round = this.round ?? (this.round = box(this.track.shape(0)));
    const R = Math.hypot(round.w, round.h) / 2;
    const yaw = this.yaw * (1 - k), tilt = mix(0.92, 0, k), cs = Math.cos(yaw), sn = Math.sin(yaw), st = Math.sin(tilt), ct = Math.cos(tilt);
    const middle = phone || this.centred;
    const s0 = phone ? (w * 0.49) / R : Math.min((w * (middle ? 0.42 : 0.318)) / R, (h * 0.6) / R), s1 = (w - this.side() * 2) / b.w;
    const cx = mix(middle ? w * 0.5 : w * 0.69, w / 2, smooth(k * 1.5));
    // While it opens, the scale is held back so that the wall never runs off the page.
    const S = k > 0.02 ? Math.min(mix(s0, s1, k), (2 * (Math.min(cx, w - cx) - 14)) / (b.w * Math.abs(cs) + b.h * Math.abs(sn))) : s0;
    const floor = phone ? 0.7 : 0.88, tall = h * (phone ? 0.34 : 0.47);
    const cy = mix(phone ? h * 0.6 : h * 0.585, h * floor, k), H = mix(phone ? 74 : Math.min(w * 0.105, 150), tall, k) * (0.02 + 0.98 * smooth(this.grown));
    c.clearRect(0, 0, w, h);
    const X = new Float64Array(n + 1), Y = new Float64Array(n + 1), Z = new Float64Array(n + 1), lift = k < 1 ? ct + (1 - ct) * k : 1;
    for (let i = 0; i <= n; i++) {
      const x = (p[i * 2] - b.x) * S, y = (p[i * 2 + 1] - b.y) * S;
      X[i] = cx + x * cs - y * sn;
      Y[i] = cy + (x * sn + y * cs) * st;
      Z[i] = ((H * v[i]) / top) * lift;
    }
    const order = Array.from({ length: n }, (_, i) => i);
    if (k < 0.98) order.sort((i, j) => Y[i] + Y[i + 1] - Y[j] - Y[j + 1]);
    const left = cx - (b.w * S) / 2, right = cx + (b.w * S) / 2;
    if (k > 0.3) {
      c.globalAlpha = (k - 0.3) / 0.7;
      type(c, 13, 600);
      c.fillStyle = "#a3a1a6";
      c.strokeStyle = "#33262a";
      c.lineWidth = 1;
      for (const s of [100, 200, 300]) {
        const y = Math.round(cy - (tall * s) / top) + 0.5;
        if (s > top * 1.02) continue;
        c.beginPath();
        c.moveTo(left, y);
        c.lineTo(right, y);
        c.stroke();
        c.fillText(s + (s + 100 > top * 1.02 ? " km/h" : ""), left, y - 6);
      }
      c.globalAlpha = 1;
    }
    c.lineCap = "butt";
    if (k < 0.6) {
      // A soft glow on the ground below the wall.
      c.globalAlpha = (1 - k / 0.6) * 0.5;
      const step = this.light ? 3 : 1;
      for (let i = 0; i < n; i += step) {
        const j = Math.min(n, i + step), a = this.base[i][1], g = c.createLinearGradient(0, Y[i], 0, Y[i] + Z[i] * 0.5 + 1);
        g.addColorStop(0, `rgba(${a[0]},${a[1]},${a[2]},.42)`);
        g.addColorStop(1, "rgba(20,2,1,0)");
        c.fillStyle = g;
        c.beginPath();
        c.moveTo(X[i], Y[i]);
        for (let m = i + 1; m <= j; m++) c.lineTo(X[m], Y[m]);
        for (let m = j; m >= i; m--) c.lineTo(X[m], Y[m] + Z[m] * 0.5);
        c.fill();
      }
      c.globalAlpha = 1;
    }
    c.lineWidth = 1.6;
    for (const i of order) {
      const dx = X[i + 1] - X[i], dy = Y[i + 1] - Y[i], facing = Math.abs(dx) / (Math.hypot(dx, dy) + 0.01), dim = 1 - (1 - facing) * 0.45 * (1 - k);
      const [foot, head, edge] = this.base[i], g = c.createLinearGradient(0, Y[i], 0, Y[i] - Math.max(Z[i], 1));
      g.addColorStop(0, css(foot, dim * mix(1, 0.7, k)));
      g.addColorStop(1, css(head, dim));
      c.fillStyle = g;
      const e = dx >= 0 ? 0.7 : -0.7; // a hair of overlap, so no gaps show between the pieces
      c.beginPath();
      c.moveTo(X[i] - e, Y[i]);
      c.lineTo(X[i + 1] + e, Y[i + 1]);
      c.lineTo(X[i + 1] + e, Y[i + 1] - Z[i + 1]);
      c.lineTo(X[i] - e, Y[i] - Z[i]);
      c.fill();
      c.strokeStyle = edge;
      c.beginPath();
      c.moveTo(X[i], Y[i] - Z[i]);
      c.lineTo(X[i + 1], Y[i + 1] - Z[i + 1]);
      c.stroke();
    }
    type(c, phone ? 13 : 15, 750);
    c.textAlign = "center";
    let lx = -99, ly = -99;
    for (const q of lap.corners) {
      const i = Math.round(q.at * n) % n, x = X[i], y = Y[i];
      if (k < 0.5) {
        if (phone || Math.hypot(x - lx, y - Z[i] - ly) < 22) continue;
        c.globalAlpha = (1 - k * 2) * smooth(this.grown * 2 - 1);
        c.fillStyle = "#fff";
        c.fillText(q.name, x, y - Z[i] - 10);
        lx = x;
        ly = y - Z[i];
      } else {
        if (x - lx < 17) continue;
        c.globalAlpha = k * 2 - 1;
        c.fillStyle = "#cfccce";
        c.fillText(q.name, x, y + 24);
        lx = x;
      }
    }
    c.globalAlpha = 1;
    c.textAlign = "left";
    if (this.grown > 0.9) {
      const u = this.at * n, j = Math.floor(u) % n, f = u - Math.floor(u), x = mix(X[j], X[j + 1], f), y = mix(Y[j] - Z[j], Y[j + 1] - Z[j + 1], f) - 16;
      c.strokeStyle = c.fillStyle = "#fff";
      c.lineWidth = 2;
      c.beginPath();
      c.moveTo(x, mix(Y[j], Y[j + 1], f));
      c.lineTo(x, y);
      c.stroke();
      c.beginPath();
      c.arc(x, y, 6, 0, 7);
      c.fill();
    }
    this.onSpeed(this.speedAt(this.at), this.at);
  }
}

/** Words for a place on the lap: at a corner, or on the way to the next one. */
export function whereabouts(corners: Corner[], at: number): string {
  const here = corners.find((c) => Math.abs(c.at - at) < 0.012);
  return here ? `turn ${here.name}` : `towards turn ${(corners.find((c) => c.at > at) ?? corners[0]).name}`;
}
