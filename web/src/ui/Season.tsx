import { useEffect, useMemo, useRef, useState, type CSSProperties } from "react";
import type { Day } from "../lib/season";
import { keep, recall, useSettings } from "../lib/settings";
import { smooth } from "../lib/track";
import type { Shown } from "./Feature";
import { Plate } from "./bits";
import { crewOf, useShows } from "./shows";

/** The chosen team. It follows the driver who was chosen on another page. */
export function useTeam(people: Shown["people"], allowed: string[], asked: string | null): [string, (t: string) => void] {
  const [team, set] = useState(() => { const t = asked ?? people.get(recall("driver") ?? "")?.team; return t && allowed.includes(t) ? t : allowed[0]; });
  useShows(crewOf(people, [team]), crewOf(people, allowed));
  return [team, (t) => { set(t); const d = [...people.values()].find((p) => p.team === t); if (d && people.get(recall("driver") ?? "")?.team !== t) keep("driver", d.code); }];
}
export function Teams({ year, teams, team, pick, note }: { year: number; teams: string[]; team: string; pick: (t: string) => void; note: (t: string) => string }) {
  return <ol className="rail" aria-label="Teams">{teams.map((t) => <li key={t}><button aria-pressed={t === team} onClick={() => pick(t)}><Plate year={year} team={t} /><span>{t}</span><b>{note(t)}</b></button></li>)}</ol>;
}

export type Line = { name: string; color: string; values: (number | null)[]; strong: boolean };
export const W = 1000, H = 330;
/** A season from left to right, quicker at the top. The lines draw themselves and wait for a moment at `pause`. */
export function SeasonChart({ days, lines, at, chosen, choose, steps, pause, label, dots, span }: {
  days: Day[]; lines: Line[]; at: number; chosen?: number; choose?: (i: number) => void; steps?: { from: number; to: number; value: number }[]; pause?: number | null; label: string; dots?: { i: number; many: number }[]; span?: [number, number];
}) {
  const all = lines.flatMap((l) => l.values.filter((v): v is number => v !== null)), low = Math.min(-0.2, ...all), high = Math.max(0.2, ...all);
  const X = (i: number) => 28 + (i / (days.length - 1)) * (W - 56), Y = (v: number) => 34 + ((v - low) / (high - low)) * (H - 74);
  const path = (v: (number | null)[]) => { let on = false; return v.map((y, i) => { if (y === null) return ""; const s = `${on ? "L" : "M"}${X(i).toFixed(1)} ${Y(y).toFixed(1)}`; on = true; return s; }).join(""); };
  const main = lines.find((l) => l.strong), stop = pause === null || pause === undefined ? 50 : (X(pause) / W) * 100;
  return (
    <div className="plot year">
      <span className="up">Quicker than the middle team</span><span className="down">Slower</span>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={label}>
        {span && <rect x={X(span[0]) - 14} width={X(span[1]) - X(span[0]) + 28} y="0" height={H} fill="#2f2f36" />}
        {days.map((d, i) => d.wet && <rect key={d.event} x={X(i) - 14} width="28" y="0" height={H} fill="#1b2430" />)}
        <line x1={X(at)} x2={X(at)} y1="0" y2={H} stroke="#e10600" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        <line x1="0" x2={W} y1={Y(0)} y2={Y(0)} stroke="#a3a1a6" vectorEffect="non-scaling-stroke" />
        {chosen !== undefined && <line x1={X(chosen)} x2={X(chosen)} y1="0" y2={H} stroke="#f7f5f4" strokeWidth="1.5" strokeDasharray="4 5" vectorEffect="non-scaling-stroke" />}
      </svg>
      <div className={pause === null || pause === undefined ? "drawn" : "drawn waits"} key={`${main?.name}${pause}`} style={{ "--at": `${100 - stop}%` } as CSSProperties}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">
          {lines.map((l) => <path key={l.name} d={path(l.values)} fill="none" stroke={l.color} strokeWidth={l.strong ? 4 : 1.4} opacity={l.strong ? 1 : 0.65} vectorEffect="non-scaling-stroke" />)}
          {steps?.map((s) => <line key={s.from} x1={X(s.from)} x2={X(s.to)} y1={Y(s.value)} y2={Y(s.value)} stroke="#fff" strokeWidth="3" strokeDasharray="10 6" vectorEffect="non-scaling-stroke" />)}
        </svg>
        {main?.values.map((v, i) => v !== null && <i key={i} style={{ left: `${X(i) / 10}%`, top: `${(Y(v) / H) * 100}%`, background: main.color }} />)}
      </div>
      {dots?.map((p) => <em key={p.i} style={{ left: `${X(p.i) / 10}%` }} title={`${p.many} parts declared`} />)}
      {choose && <div className="days">{days.map((d, i) => <button key={d.event} aria-pressed={i === chosen} aria-label={d.name} style={{ left: `${X(i) / 10}%`, width: `${94 / days.length}%` }} onClick={() => choose(i)} />)}</div>}
    </div>
  );
}

const N = 240;
/** N points around an outline, inside a box, starting at the start line. */
function shape(flat: number[], w: number, h: number, pad: number): Float32Array {
  const m = flat.length / 2, out = new Float32Array(N * 2), xs = flat.filter((_, i) => i % 2 === 0), ys = flat.filter((_, i) => i % 2 === 1);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), s = Math.min((w - 2 * pad) / (x1 - x0), (h - 2 * pad) / (y1 - y0));
  for (let i = 0; i < N; i++) { const k = Math.floor((i * m) / N); out[i * 2] = w / 2 + (xs[k] - (x0 + x1) / 2) * s; out[i * 2 + 1] = h / 2 - (ys[k] - (y0 + y1) / 2) * s; }
  return out;
}
/** One circuit turning into the next one. */
export function Morph({ from, to, arrived, label }: { from: number[]; to: number[]; arrived: boolean; label: string }) {
  const path = useRef<SVGPathElement>(null), road = useRef<SVGPathElement>(null), now = useRef(arrived ? 1 : 0), { motion } = useSettings();
  const [a, b] = useMemo(() => [shape(from, 900, 420, 40), shape(to, 900, 420, 40)], [from, to]);
  useEffect(() => {
    let frame = 0, last = 0;
    const goal = arrived ? 1 : 0;
    const draw = () => {
      const k = smooth(now.current);
      let d = "";
      for (let i = 0; i < N; i++) d += `${i ? "L" : "M"}${(a[i * 2] + (b[i * 2] - a[i * 2]) * k).toFixed(1)} ${(a[i * 2 + 1] + (b[i * 2 + 1] - a[i * 2 + 1]) * k).toFixed(1)}`;
      path.current?.setAttribute("d", `${d}Z`);
      road.current?.setAttribute("d", `${d}Z`);
    };
    const step = (t: number) => {
      const move = last ? Math.min(60, t - last) / 1400 : 0;
      last = t;
      now.current = goal ? Math.min(1, now.current + move) : Math.max(0, now.current - move);
      draw();
      if (now.current !== goal) frame = requestAnimationFrame(step);
    };
    if (!motion) now.current = goal;
    draw();
    if (now.current !== goal) frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [a, b, arrived, motion]);
  return <svg className="morph" viewBox="0 0 900 420" role="img" aria-label={label}><path ref={road} fill="none" stroke="#36363d" strokeWidth="17" strokeLinejoin="round" /><path ref={path} fill="none" stroke="#f7f5f4" strokeWidth="4" strokeLinejoin="round" /></svg>;
}
