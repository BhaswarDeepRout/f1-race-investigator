import { personOf, teamOf, type Team } from "./grid";

/* Original artwork: helmets, team plates and cars. No real helmet design, photo or logo is copied. */

export type Who = { year: number; code: string; team: string; second: boolean };
let made = 0;

/** Which of our four patterns a driver wears. Teammates never share one. */
export function patternOf(w: Who, mate?: Who): number {
  const v = (x: Who) => (personOf(x.year, x.code).number * 7 + x.code.charCodeAt(1)) % 4;
  return w.second && mate && v(w) === v(mate) ? (v(w) + 1) % 4 : v(w);
}

/** A helmet in the team's colours. The second driver's colours are swapped. */
export function helmet(w: Who, withNumber: boolean, pattern = patternOf(w)): string {
  const t = teamOf(w.year, w.team), id = `h${++made}`;
  const A = w.second ? t.dark : t.main, B = w.second ? t.main : t.dark, c = t.accent;
  const art = [
    `<path d="M-2 40Q40 4 104 24L104 12Q50 -14 -2 22Z" fill="${B}"/><path d="M-2 47Q40 13 104 31" stroke="${c}" stroke-width="3" fill="none"/>`,
    `<path d="M2 96L34 -2H56L22 96Z" fill="${B}"/><path d="M27 96L61 -2H67L33 96Z" fill="${c}"/>`,
    `<path d="M0 62Q40 52 104 66V100H0Z" fill="${B}"/><path d="M0 60Q40 50 104 64" stroke="${c}" stroke-width="3.5" fill="none"/>`,
    `<path d="M20 -4Q38 40 6 92L-6 92V-4Z" fill="${B}"/><path d="M24 -4Q44 40 10 92" stroke="${c}" stroke-width="4" fill="none"/><path d="M50 2Q80 4 100 24L100 -4H50Z" fill="${B}"/>`,
  ][pattern];
  const number = withNumber
    ? `<text x="29" y="66" text-anchor="middle" font-family="Archivo" font-weight="900" font-size="25" style="font-stretch:75%" fill="#fff" stroke="#000" stroke-width="4" paint-order="stroke" stroke-linejoin="round">${personOf(w.year, w.code).number}</text>`
    : "";
  return `<svg viewBox="0 0 108 96" aria-hidden="true" focusable="false"><defs><clipPath id="${id}"><path d="M8 54C5 24 28 5 56 5c27 0 41 17 43 37l3 18c1 6-1 9-2 13-2 9-9 14-19 15l-42 3C20 92 10 78 8 54Z"/></clipPath><linearGradient id="${id}v" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3c3f49"/><stop offset=".45" stop-color="#101116"/><stop offset="1" stop-color="#050506"/></linearGradient></defs>
<g clip-path="url(#${id})"><rect x="-4" y="-4" width="116" height="104" fill="${A}"/>${art}<path d="M-4 66Q30 88 112 74V104H-4Z" fill="#000" opacity=".26"/><path d="M16 34Q30 12 58 11" stroke="#fff" stroke-width="5" stroke-linecap="round" fill="none" opacity=".5"/></g>
<path d="M8 54C5 24 28 5 56 5c27 0 41 17 43 37l3 18c1 6-1 9-2 13-2 9-9 14-19 15l-42 3C20 92 10 78 8 54Z" fill="none" stroke="#fff" stroke-opacity=".22" stroke-width="1.5"/>
<path d="M55 31Q80 27 98 34L102 55Q82 60 62 58Q50 55 49 44Q49 34 55 31Z" fill="url(#${id}v)" stroke="#000" stroke-width="2.5"/><path d="M59 36Q76 33 92 37" stroke="#fff" stroke-width="2.6" stroke-linecap="round" fill="none" opacity=".55"/><circle cx="50" cy="45" r="4.6" fill="#1b1b1f" stroke="#fff" stroke-opacity=".4"/><path d="M80 71l15-2M79 77l14-2" stroke="#000" stroke-width="3" stroke-linecap="round" opacity=".6"/>${number}</svg>`;
}

/** A car seen from above, pointing right, `size` long. The second driver's car is hollow: dark with a coloured edge. */
export function drawCar(c: CanvasRenderingContext2D, t: Team, second: boolean, size: number) {
  const u = size / 20;
  c.save();
  c.scale(u, u);
  c.fillStyle = "#8b8b95";
  for (const [x, y] of [[-7.6, -4.7], [-7.6, 2.3], [3.6, -4.5], [3.6, 2.3]]) c.fillRect(x, y, 3.8, 2.2);
  c.beginPath();
  c.moveTo(9.6, -0.9);
  for (const [x, y] of [[9.6, 0.9], [4, 1.7], [2, 3.5], [-3.6, 3.7], [-7.5, 1.9], [-7.5, -1.9], [-3.6, -3.7], [2, -3.5], [4, -1.7]]) c.lineTo(x, y);
  c.closePath();
  c.fillStyle = second ? "#0a0a0b" : t.main;
  c.fill();
  if (second) {
    c.strokeStyle = t.main;
    c.lineWidth = 1.5;
    c.stroke();
  }
  c.fillStyle = t.main;
  c.fillRect(8.1, -3.5, 1.6, 7);
  c.fillStyle = second ? t.main : t.accent;
  c.fillRect(-9.4, -2.9, 1.9, 5.8);
  c.fillRect(-7, -0.45, 6, 0.9);
  c.fillStyle = second ? t.accent : "#0a0a0b";
  c.beginPath();
  c.ellipse(0.6, 0, second ? 1.7 : 2.2, second ? 0.9 : 1.15, 0, 0, 7);
  c.fill();
  c.restore();
}
