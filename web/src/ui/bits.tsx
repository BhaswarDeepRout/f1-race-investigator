import { memo, useEffect, useMemo, useState } from "react";
import { helmet, patternOf, type Who } from "../lib/art";
import { load, type Circuit } from "../lib/data";
import { TYRES } from "../lib/format";
import { teamOf } from "../lib/grid";

export function useData<T>(path: string | null): T | null {
  const [state, set] = useState<{ path: string; data: T } | null>(null);
  useEffect(() => {
    if (!path) return;
    let on = true;
    load<T>(path).then((data) => on && set({ path, data }), (e) => console.error(e));
    return () => { on = false; };
  }, [path]);
  return state && state.path === path ? state.data : null;
}

/** Everyone in a race with their team, and whether they are the second driver of it. */
export function lineUp(year: number, teams: Record<string, string>): Map<string, Who & { mate?: Who }> {
  const first = new Map<string, Who & { mate?: Who }>(), out = new Map<string, Who & { mate?: Who }>();
  for (const [code, team] of Object.entries(teams)) {
    const mate = first.get(team), me: Who & { mate?: Who } = { year, code, team, second: !!mate, mate };
    if (!mate) first.set(team, me);
    out.set(code, me);
  }
  return out;
}

/** Everyone of a season. Whoever is in a race of the app comes first, in its order, so that a driver has the same helmet on every page. */
/** The drivers of one race. Those without a full lap come last: an incident can be about them, and their teammate keeps the same helmet as in every other race. */
export function lineUpOf({ year, teams, also }: { year: number; teams: Record<string, string>; also?: Record<string, string> }): ReturnType<typeof lineUp> {
  if (!also) return lineUp(year, teams);
  const all = { ...teams, ...also }, who = lineUp(year, Object.fromEntries(Object.keys(all).sort().map((c) => [c, all[c]])));
  return new Map([...Object.keys(teams), ...Object.keys(also)].map((c) => [c, who.get(c)!]));
}
export function everyone(year: number, teams: Record<string, string>, homes: { year: number; teams: Record<string, string> }[]): ReturnType<typeof lineUp> {
  const shown = homes.filter((r) => r.year === year).flatMap((r) => Object.keys(r.teams)).filter((c) => c in teams);
  return lineUp(year, Object.fromEntries([...new Set([...shown, ...Object.keys(teams).sort()])].map((c) => [c, teams[c]])));
}

/** Our own helmet for a driver. Decoration only, because the name is always beside it. */
export const Helmet = memo(function Helmet({ who, number = false, turned = false }: { who: Who & { mate?: Who }; number?: boolean; turned?: boolean }) {
  const art = useMemo(() => helmet(who, number, patternOf(who, who.mate)), [who, number]);
  return <span className={turned ? "hm turned" : "hm"} aria-hidden="true" dangerouslySetInnerHTML={{ __html: art }} />;
});
export const Plate = memo(function Plate({ year, team }: { year: number; team: string }) {
  const t = teamOf(year, team);
  return <span className="plate" aria-hidden="true" style={{ "--a": t.main, "--b": t.dark, "--c": t.accent } as React.CSSProperties}><i /><b>{t.code}</b></span>;
});

const TYRE: Record<string, string> = { S: "#ff3b30", M: "#ffd21f", H: "#f4f4f4", I: "#3ddc62", W: "#4f9dff", "?": "#a3a1a6" };
export const Tyre = ({ kind }: { kind: string }) => <span className="ty" style={{ borderColor: TYRE[kind] }} title={`${TYRES[kind]} tyres`}>{kind}</span>;

/** Digits that roll to their new value. */
export function Roll({ value }: { value: number }) {
  return (
    <span role="text" aria-label={String(value)} style={{ display: "inline-flex", overflow: "hidden", height: "0.94em", verticalAlign: "bottom" }}>
      {[...String(value)].map((d, i, all) => (
        <span key={all.length - i} aria-hidden style={{ display: "block", transform: `translateY(${-Number(d) * 10}%)`, transition: "transform 0.3s cubic-bezier(0.3, 0.7, 0.2, 1)", height: "9.4em" }}>
          {"0123456789".split("").map((n) => <span key={n} style={{ display: "block", height: "0.94em", lineHeight: "0.94" }}>{n}</span>)}
        </span>
      ))}
    </span>
  );
}

export function pathOf(points: number[], w: number, h: number, pad = 5, step = 4): string {
  const xs = points.filter((_, i) => i % 2 === 0), ys = points.filter((_, i) => i % 2 === 1);
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys), s = Math.min((w - 2 * pad) / (x1 - x0), (h - 2 * pad) / (y1 - y0));
  let d = "";
  for (let i = 0; i < xs.length; i += step) d += `${i ? "L" : "M"}${(w / 2 + (xs[i] - (x0 + x1) / 2) * s).toFixed(1)} ${(h / 2 - (ys[i] - (y0 + y1) / 2) * s).toFixed(1)}`;
  return `${d}Z`;
}
/** A small outline of a real circuit. Nothing is drawn until its data has arrived. */
export function Outline({ id }: { id: string }) {
  const c = useData<Circuit>(`circuits/${id}.json`);
  return <svg viewBox="0 0 130 56" aria-hidden="true">{c && <path d={pathOf(c.points, 130, 56)} fill="none" stroke="currentColor" strokeWidth="3" strokeLinejoin="round" />}</svg>;
}
const icon = { fill: "none", stroke: "currentColor", strokeWidth: 2, strokeLinecap: "round" as const, strokeLinejoin: "round" as const, viewBox: "0 0 24 24", "aria-hidden": true };
export const Moves = () => <svg {...icon}><path d="M3 8h11M3 12h7M3 16h11M17 7l4 5-4 5" /></svg>;
export const Still = () => <svg {...icon}><path d="M8 5v14M16 5v14" /></svg>;
