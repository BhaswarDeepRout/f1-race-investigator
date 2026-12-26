type RGB = [number, number, number];
const rgb = (hex: string): RGB => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as RGB;
const linear = (v: number) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const luminance = (hex: string) => {
  const [r, g, b] = rgb(hex).map(linear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export function contrast(a: string, b: string): number {
  const [x, y] = [luminance(a), luminance(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
}
export const fade = (hex: string, alpha: number) => `rgba(${rgb(hex).join()},${alpha})`;
/** The same colour, light enough for small text on black. */
export function onBlack(hex: string): string {
  for (let k = 0; k <= 1; k += 0.1) {
    const out = `#${rgb(hex).map((v) => Math.round(v + (255 - v) * k).toString(16).padStart(2, "0")).join("")}`;
    if (contrast(out, "#121214") >= 5) return out;
  }
  return "#ffffff";
}

// How colours look to people who do not see red or green well (Machado and others, 2009).
const SIGHT = [
  [1, 0, 0, 0, 1, 0, 0, 0, 1],
  [0.152286, 1.052583, -0.204868, 0.114503, 0.786281, 0.099216, -0.003882, -0.048116, 1.051998],
  [0.367322, 0.860646, -0.227968, 0.280085, 0.672501, 0.047413, -0.01182, 0.04294, 0.968881],
];
function lab(hex: string, m: number[]): RGB {
  const [r, g, b] = rgb(hex).map(linear);
  const [x, y, z] = [0, 3, 6].map((i) => Math.max(0, m[i] * r + m[i + 1] * g + m[i + 2] * b));
  const l = Math.cbrt(0.4122214708 * x + 0.5363325363 * y + 0.0514459929 * z), q = Math.cbrt(0.2119034982 * x + 0.6806995451 * y + 0.1073969566 * z), s = Math.cbrt(0.0883024619 * x + 0.2817188376 * y + 0.6299787005 * z);
  return [0.2104542553 * l + 0.793617785 * q - 0.0040720468 * s, 1.9779984951 * l - 2.428592205 * q + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * q - 0.808675766 * s];
}
/** How far apart two colours look, at worst, to people with and without colour blindness. 100 is black against white. */
export function apart(a: string, b: string): number {
  return 100 * Math.min(...SIGHT.map((m) => { const p = lab(a, m), q = lab(b, m); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); }));
}
/** Closer than this, two thin lines are hard to tell apart. Blue and teal of similar brightness score 29, blue and orange 31. */
export const CLEAR = 30;
/** Two line colours that are easy to tell apart. When the team colours are too close, the second driver gets another one, and the label says so. */
export function pairColors(a: string, b: string): { a: string; b: string; name: string | null } {
  if (apart(a, b) >= CLEAR) return { a, b, name: null };
  const other: [string, string][] = [["#f7f5f4", "white"], ["#35c9ff", "light blue"], ["#ff8a1f", "orange"], ["#ff6fb1", "pink"], ["#4f7dff", "blue"]];
  // White wins when it is nearly as good, because it also differs in brightness.
  const score = (hex: string) => apart(a, hex) + (hex === other[0][0] ? 3 : 0);
  const [hex, name] = other.reduce((m, x) => (score(x[0]) > score(m[0]) ? x : m));
  return { a, b: hex, name };
}
