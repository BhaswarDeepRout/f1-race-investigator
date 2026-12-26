/** A canvas that keeps its size and sharpness right, knows whether it can be seen, and draws less sharply by itself when frames stay slow. */
export class Surface {
  readonly c: CanvasRenderingContext2D;
  w = 0;
  h = 0;
  /** Pixels per CSS pixel. */
  q = 1;
  seen = false;
  private most = 2;
  private slow = 16;
  private watch: ResizeObserver;
  private eye: IntersectionObserver;

  constructor(readonly canvas: HTMLCanvasElement, private draw: () => void, private shown: (seen: boolean) => void = () => {}) {
    this.c = canvas.getContext("2d")!;
    this.watch = new ResizeObserver(() => this.fit());
    this.watch.observe(canvas);
    this.eye = new IntersectionObserver(([e]) => {
      this.seen = e.isIntersecting;
      this.shown(this.seen);
    });
    this.eye.observe(canvas);
    document.fonts?.ready.then(() => this.w && this.draw());
  }

  destroy() {
    this.watch.disconnect();
    this.eye.disconnect();
  }

  fit() {
    const r = this.canvas.getBoundingClientRect();
    if (!r.width || !r.height) return;
    this.q = Math.min(window.devicePixelRatio || 1, this.most);
    this.w = r.width;
    this.h = r.height;
    this.canvas.width = Math.round(r.width * this.q);
    this.canvas.height = Math.round(r.height * this.q);
    this.reset();
    this.draw();
  }

  reset() {
    this.c.setTransform(this.q, 0, 0, this.q, 0, 0);
  }

  /** Call once a frame with the time since the last one. */
  pace(ms: number) {
    if (ms > 200) return;
    this.slow = this.slow * 0.97 + ms * 0.03;
    if (this.slow > 23 && this.q > 1) {
      this.most = Math.max(1, this.q - 0.5);
      this.slow = 16;
      this.fit();
    }
  }
}
export function type(c: CanvasRenderingContext2D, size: number, weight = 750, stretch: CanvasFontStretch = "condensed") {
  c.font = `${weight} ${size}px Archivo, system-ui, sans-serif`;
  if ("fontStretch" in c) c.fontStretch = stretch;
}
export const clamp = (x: number, a: number, b: number) => Math.min(b, Math.max(a, x));
export const between = (a: number, b: number, k: number) => a + (b - a) * k;
/** A value from a list at a share (0 to 1) of its length. */
export function read(list: ArrayLike<number>, share: number): number {
  const x = clamp(share, 0, 1) * (list.length - 1), i = Math.min(Math.floor(x), list.length - 2);
  return list[i] + (list[i + 1] - list[i]) * (x - i);
}
