import { drawCar } from "./art";
import type { Corner } from "./data";
import type { Team } from "./grid";
import { clamp, Surface, type } from "./surface";
import { Track } from "./track";

export type MapCar = { code: string; team: Team; second: boolean };
export type Shown = { code: string; laps: number; dim: boolean };
const LINE: Record<string, string> = { yellow: "#ffd21f", "virtual safety car": "#ffd21f", "safety car": "#ffd21f", "red flag": "#e10600" };
const N = 400;
const SMALL = 25, BIG = 36, SHARP = 2;

export type Box = { x0: number; y0: number; x1: number; y1: number };
const meet = (a: Box, b: Box) => a.x0 < b.x1 && a.x1 > b.x0 && a.y0 < b.y1 && a.y1 > b.y0;

/** Where a car's label fits: above or below the car (the side it had before comes first), else beside it, else, if it must be shown, a little further away. Never on a box that must stay free. */
export function labelBox(x: number, y: number, wide: number, w: number, before: number, taken: Box[], must = true): { box: Box; side: number } | null {
  const at = (cx: number, base: number): Box => {
    const c = clamp(cx, wide / 2 + 2, w - wide / 2 - 2);
    return { x0: c - wide / 2, x1: c + wide / 2, y0: base - 15, y1: base + 5 };
  };
  const above = { box: at(x, y - 24), side: -1 }, below = { box: at(x, y + 36), side: 1 }, off = wide / 2 + 26;
  const tries = [...(before > 0 ? [below, above] : [above, below]), { box: at(x + off, y + 5), side: before }, { box: at(x - off, y + 5), side: before }];
  if (must) for (const more of [22, 44, 66, 88]) tries.push({ box: at(x, y + 36 + more), side: 1 }, { box: at(x, y - 24 - more), side: -1 });
  return tries.find((t) => !taken.some((o) => meet(t.box, o))) ?? null;
}

/** Fits the outline into a box, with room above and below, and writes its points to `m`. */
export function layTrack(p: Float64Array, m: Float32Array, w: number, h: number, up: number, low: number, side = 42) {
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
  for (let i = 0; i <= N; i++) {
    x0 = Math.min(x0, p[i * 2]); x1 = Math.max(x1, p[i * 2]);
    y0 = Math.min(y0, p[i * 2 + 1]); y1 = Math.max(y1, p[i * 2 + 1]);
  }
  const S = Math.min((w - 2 * side) / (x1 - x0), (h - up - low) / (y1 - y0)), X = w / 2, Y = up + (h - up - low) / 2;
  for (let i = 0; i <= N; i++) {
    m[i * 2] = X + (p[i * 2] - (x0 + x1) / 2) * S;
    m[i * 2 + 1] = Y + (p[i * 2 + 1] - (y0 + y1) / 2) * S;
  }
}
/** The place of a car that has driven this many laps, and the direction of the track there. */
export function onTrack(m: Float32Array, laps: number): [number, number, number, number] {
  const u = (((laps % 1) + 1) % 1) * N, i = Math.min(N - 1, u | 0), f = u - i, j = i * 2;
  const dx = m[j + 2] - m[j], dy = m[j + 3] - m[j + 1];
  return [m[j] + dx * f, m[j + 1] + dy * f, dx, dy];
}
export function startLine(c: CanvasRenderingContext2D, m: Float32Array) {
  const l = Math.hypot(m[2] - m[0], m[3] - m[1]) || 1, nx = (-(m[3] - m[1]) / l) * 13, ny = ((m[2] - m[0]) / l) * 13;
  c.strokeStyle = "#fff";
  c.lineWidth = 3;
  c.lineCap = "butt";
  c.beginPath();
  c.moveTo(m[0] - nx, m[1] - ny);
  c.lineTo(m[0] + nx, m[1] + ny);
  c.stroke();
}
/** Corner numbers, on the side with more room. A number without room is left out. */
export function cornerNumbers(c: CanvasRenderingContext2D, m: Float32Array, corners: Corner[], small: boolean, strong?: (name: string) => boolean) {
  const far = small ? 17 : 21, need = small ? 14 : 17;
  c.textAlign = "center";
  c.textBaseline = "middle";
  const put: [number, number][] = [];
  // Numbers that stand out are placed first, so that a neighbour cannot push them away.
  for (const q of strong ? [...corners].sort((a, b) => Number(strong(b.name)) - Number(strong(a.name))) : corners) {
    const i = Math.min(N - 1, Math.floor(q.at * N)), dx = m[i * 2 + 2] - m[i * 2], dy = m[i * 2 + 3] - m[i * 2 + 1], d = Math.hypot(dx, dy) || 1;
    const places = [1, -1].map((s) => {
      const x = m[i * 2] - (dy / d) * far * s, y = m[i * 2 + 1] + (dx / d) * far * s;
      let room = Infinity;
      for (let k = 0; k <= N; k++) room = Math.min(room, Math.hypot(m[k * 2] - x, m[k * 2 + 1] - y));
      return { x, y, room };
    });
    const best = places[0].room > places[1].room ? places[0] : places[1];
    if (best.room < (strong?.(q.name) ? need - 6 : need) || put.some(([x, y]) => Math.hypot(x - best.x, y - best.y) < 15)) continue;
    put.push([best.x, best.y]);
    const on = strong?.(q.name);
    type(c, (small ? 12 : 13) + (on ? 3 : 0), on ? 850 : 700);
    c.fillStyle = on ? "#fff" : "#8d8b91";
    c.fillText(q.name, best.x, best.y);
  }
  c.textAlign = "left";
  c.textBaseline = "alphabetic";
}

/** The circuit seen from above with every car on it. The track is drawn once and reused, and so is each car. */
export class MapView {
  private s: Surface;
  private round: Float64Array;
  private xy = new Float32Array(N * 2 + 2);
  private track = document.createElement("canvas");
  private key = "";
  private cars = new Map<string, { near: HTMLCanvasElement; far: HTMLCanvasElement; color: string }>();
  private side: Record<string, number> = {};
  private frame = 0;
  private last = 0;
  status = "clear";
  picked = "";
  /** Parts of the map covered by the lap counter, the weather, the flag and the driver card. No label goes there. */
  keep: Box[] = [];
  /** The labels drawn last, for the checks. */
  labels: { code: string; box: Box }[] = [];
  /** The cars in order, first place first. */
  shown: () => Shown[] = () => [];
  /** Called before every frame while running. Returns false to stop. */
  step: ((ms: number) => boolean) | null = null;
  /** Milliseconds spent drawing, for the speed test. */
  spent: number[] = [];

  constructor(canvas: HTMLCanvasElement, points: number[], private corners: Corner[], cars: MapCar[]) {
    this.round = new Track(points, N).shape(0);
    for (const x of cars) this.cars.set(x.code, { near: sprite(x, BIG), far: sprite(x, SMALL), color: x.team.main });
    this.s = new Surface(canvas, () => this.paint(), (seen) => seen && this.run());
  }

  destroy() {
    cancelAnimationFrame(this.frame);
    this.s.destroy();
  }

  run() {
    if (this.frame || !this.step) return;
    this.last = 0;
    this.frame = requestAnimationFrame(this.tick);
  }

  private tick = (t: number) => {
    this.frame = 0;
    const ms = this.last ? t - this.last : 0;
    if (this.last) this.s.pace(ms);
    this.last = t;
    if (!this.step || !this.step(Math.min(ms, 60))) return this.paint();
    const began = performance.now();
    this.paint();
    if (this.spent.length < 5000) this.spent.push(performance.now() - began);
    if (this.s.seen) this.frame = requestAnimationFrame(this.tick);
  };

  private lay() {
    const { w, h, q } = this.s, key = [w, h, q, this.status].join();
    if (key === this.key) return;
    this.key = key;
    this.track.width = this.s.canvas.width;
    this.track.height = this.s.canvas.height;
    const c = this.track.getContext("2d")!, p = this.round;
    c.scale(q, q);
    const m = this.xy, low = w < 520 ? 96 : 126, up = (w < 520 ? 88 : 92) + (this.status === "red flag" ? 38 : 0);
    layTrack(p, m, w, h, up, low);
    // The driver's card stands at the bottom left. A track that would run under it gets more room below.
    if (w >= 520 && Array.from({ length: N + 1 }, (_, i) => i * 2).some((i) => m[i] < 410 && m[i + 1] > h - 152)) layTrack(p, m, w, h, up, 164);
    c.lineJoin = c.lineCap = "round";
    c.beginPath();
    c.moveTo(m[0], m[1]);
    for (let i = 1; i <= N; i++) c.lineTo(m[i * 2], m[i * 2 + 1]);
    for (const [color, wide] of [["#36363d", 17], ["#1c1c21", 14], [LINE[this.status] ?? "#e10600", this.status === "clear" ? 1.5 : 2.5]] as const) {
      c.strokeStyle = color;
      c.lineWidth = wide;
      c.stroke();
    }
    startLine(c, m);
    cornerNumbers(c, m, this.corners, w < 520);
  }

  private place(laps: number) {
    return onTrack(this.xy, laps);
  }

  paint() {
    const { c, w, canvas } = this.s;
    if (!w) return;
    this.lay();
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, canvas.width, canvas.height);
    c.drawImage(this.track, 0, 0);
    this.s.reset();
    c.lineCap = "round";
    const cars = this.shown(), small = w < 520, labels: [string, number, number, boolean][] = [];
    for (let i = cars.length - 1; i >= 0; i--) {
      const r = cars[i], art = this.cars.get(r.code)!, big = r.code === this.picked;
      if (!r.dim) {
        c.strokeStyle = art.color;
        c.lineWidth = big ? 5 : 3.5;
        for (let g = 0; g < 3; g++) {
          c.globalAlpha = [0.14, 0.3, 0.55][g];
          c.beginPath();
          for (let j = 0; j <= 3; j++) {
            const p = this.place(r.laps - (0.024 - 0.008 * g) + (j * 0.008) / 3);
            if (j) c.lineTo(p[0], p[1]);
            else c.moveTo(p[0], p[1]);
          }
          c.stroke();
        }
      }
      const [x, y, dx, dy] = this.place(r.laps);
      c.globalAlpha = r.dim ? 0.4 : 1;
      c.translate(x, y);
      if (big) {
        c.strokeStyle = "#fff";
        c.lineWidth = 2;
        c.beginPath();
        c.arc(0, 0, 22, 0, 7);
        c.stroke();
      }
      const angle = Math.atan2(dy, dx), size = (small ? 0.82 : 1) * ((big ? BIG : SMALL) + 8);
      c.rotate(angle);
      c.drawImage(big ? art.near : art.far, -size / 2, -size / 2, size, size);
      this.s.reset();
      if (big || i < 3) labels.push([r.code, x, y, big]);
    }
    c.globalAlpha = 1;
    c.textAlign = "center";
    labels.sort((a, b) => Number(b[3]) - Number(a[3]));
    const taken = [...this.keep];
    this.labels = [];
    for (const [code, x, y, big] of labels) {
      const wide = (big ? 38 : 32) + 8, spot = labelBox(x, y, wide, w, this.side[code] ?? -1, taken, big);
      if (big) taken.push({ x0: x - 23, x1: x + 23, y0: y - 23, y1: y + 23 }); // the other names keep off the chosen car
      if (!spot) continue;
      const { box } = spot;
      this.side[code] = spot.side;
      this.labels.push({ code, box });
      taken.push({ x0: box.x0 - 4, x1: box.x1 + 4, y0: box.y0 - 2, y1: box.y1 + 2 });
      type(c, big ? 18 : 15, 800);
      c.fillStyle = big ? "#fff" : "#0a0a0b";
      c.fillRect(box.x0, box.y0, wide, 20);
      c.fillStyle = big ? "#0a0a0b" : "#fff";
      c.fillText(code, box.x0 + wide / 2, box.y0 + 15);
    }
    c.textAlign = "left";
  }
}

function sprite(x: MapCar, size: number): HTMLCanvasElement {
  const e = document.createElement("canvas");
  e.width = e.height = (size + 8) * SHARP;
  const c = e.getContext("2d")!;
  c.scale(SHARP, SHARP);
  c.translate(size / 2 + 4, size / 2 + 4);
  drawCar(c, x.team, x.second, size);
  return e;
}
