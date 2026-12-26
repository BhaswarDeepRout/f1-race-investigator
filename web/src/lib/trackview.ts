import { drawCar } from "./art";
import type { Corner } from "./data";
import type { Team } from "./grid";
import { cornerNumbers, labelBox, layTrack, onTrack, startLine, type Box } from "./mapview";
import { Surface, type } from "./surface";
import { Track } from "./track";

export type Piece = { from: number; to: number; color: string; wide?: number };
export type Runner = { code: string; team: Team; second: boolean; ghost: boolean; at: number };
const N = 400;

/** The circuit from above with parts of the lap in their own colour, and up to two cars on it. */
export class TrackView {
  private s: Surface;
  private round: Float64Array;
  private xy = new Float32Array(N * 2 + 2);
  private frame = 0;
  private last = 0;
  private side: Record<string, number> = {};
  private still = document.createElement("canvas");
  private key = "";
  private shown: [Piece[], Set<string>] | null = null;
  pieces: Piece[] = [];
  /** Corner numbers that stand out. */
  strong: Set<string> = new Set();
  runners: () => Runner[] = () => [];
  /** Called before every frame while running. Returns false to stop. */
  step: ((ms: number) => boolean) | null = null;

  constructor(canvas: HTMLCanvasElement, points: number[], private corners: Corner[], private room: [number, number] = [34, 34]) {
    this.round = new Track(points, N).shape(0);
    this.s = new Surface(canvas, () => this.paint(), (seen) => seen && this.run());
    document.fonts?.ready.then(() => { this.key = ""; this.paint(); });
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
    const more = this.step?.(Math.min(ms, 60));
    this.paint();
    if (more && this.s.seen) this.frame = requestAnimationFrame(this.tick);
  };

  /** The part of the lap that is closest to a point on the page, or null when it is far from the track. */
  near(clientX: number, clientY: number): number | null {
    const r = this.s.canvas.getBoundingClientRect(), x = clientX - r.left, y = clientY - r.top;
    let best = 28, at: number | null = null;
    for (let i = 0; i < N; i++) {
      const d = Math.hypot(this.xy[i * 2] - x, this.xy[i * 2 + 1] - y);
      if (d < best) { best = d; at = i / N; }
    }
    return at;
  }

  /** The track, its colours and its numbers. Drawn once, and again only when one of them or the size changes. */
  private lay() {
    const { w, h, q } = this.s, m = this.xy, key = [w, h, q].join();
    if (key === this.key && this.shown?.[0] === this.pieces && this.shown[1] === this.strong) return;
    this.key = key;
    this.shown = [this.pieces, this.strong];
    this.still.width = this.s.canvas.width;
    this.still.height = this.s.canvas.height;
    const c = this.still.getContext("2d")!;
    c.scale(q, q);
    layTrack(this.round, m, w, h, this.room[0], this.room[1], w < 520 ? 30 : 42);
    c.lineJoin = c.lineCap = "round";
    c.beginPath();
    c.moveTo(m[0], m[1]);
    for (let i = 1; i <= N; i++) c.lineTo(m[i * 2], m[i * 2 + 1]);
    const thin = w < 520 ? 0.7 : 1; // on a phone the road is narrower, so that it does not run into itself
    for (const [color, wide] of [["#36363d", 17 * thin], ["#1c1c21", 17 * thin - 3]] as const) {
      c.strokeStyle = color;
      c.lineWidth = wide;
      c.stroke();
    }
    c.lineCap = "butt";
    for (const p of this.pieces) {
      const a = p.from * N, b = p.to * N;
      c.beginPath();
      c.moveTo(...(onTrack(m, a / N).slice(0, 2) as [number, number]));
      for (let i = Math.floor(a) + 1; i < b; i++) c.lineTo(m[i * 2], m[i * 2 + 1]);
      // The end of the lap is the last point itself, not the first one again.
      if (p.to >= 1) c.lineTo(m[N * 2], m[N * 2 + 1]);
      else c.lineTo(...(onTrack(m, b / N).slice(0, 2) as [number, number]));
      c.strokeStyle = p.color;
      c.lineWidth = (p.wide ?? 8) * thin;
      c.stroke();
    }
    startLine(c, m);
    cornerNumbers(c, m, this.corners, w < 520, (n) => this.strong.has(n));
  }

  paint() {
    const { c, w, canvas } = this.s, m = this.xy;
    if (!w) return;
    this.lay();
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, canvas.width, canvas.height);
    c.drawImage(this.still, 0, 0);
    this.s.reset();
    const cars = this.runners(), taken: Box[] = [];
    for (const r of cars) {
      const [x, y, dx, dy] = onTrack(m, r.at);
      c.save();
      c.translate(x, y);
      c.rotate(Math.atan2(dy, dx));
      if (r.ghost) {
        // A ghost is only an outline with a faint car in it.
        c.globalAlpha = 0.5;
        c.strokeStyle = "#fff";
        c.lineWidth = 1.5;
        c.setLineDash([4, 4]);
        c.strokeRect(-19, -10, 38, 20);
        c.setLineDash([]);
      }
      drawCar(c, r.team, r.second, 34);
      c.restore();
    }
    c.textAlign = "center";
    for (const r of [...cars].reverse()) {
      const [x, y] = onTrack(m, r.at), text = r.code, wide = (type(c, 15, 800), c.measureText(text).width + 16), spot = labelBox(x, y, wide, w, this.side[r.code + r.ghost] ?? (r.ghost ? 1 : -1), taken);
      if (!spot) continue;
      const { box } = spot;
      this.side[r.code + r.ghost] = spot.side;
      taken.push({ x0: box.x0 - 3, x1: box.x1 + 3, y0: box.y0 - 2, y1: box.y1 + 2 });
      c.fillStyle = r.ghost ? "#0a0a0b" : "#fff";
      c.fillRect(box.x0, box.y0, wide, 20);
      c.fillStyle = r.ghost ? "#fff" : "#0a0a0b";
      c.fillText(text, box.x0 + wide / 2, box.y0 + 15);
    }
    c.textAlign = "left";
  }
}
