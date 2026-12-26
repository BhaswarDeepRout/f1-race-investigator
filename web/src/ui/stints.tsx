import type { ReactNode } from "react";
import type { Stint } from "../lib/data";
import { TYRES } from "../lib/format";

const COLOR: Record<string, string> = { S: "#ff3b30", M: "#ffd21f", H: "#f4f4f4", I: "#3ddc62", W: "#4f9dff", "?": "#a3a1a6" };
export const tyreColor = (k: string) => COLOR[k] ?? COLOR["?"];

/** A driver's sets of tyres along the race. The letter is always there, so colour is never the only sign. */
export function StintBar({ stints, total, at, children }: { stints: Stint[]; total: number; at?: number; children?: ReactNode }) {
  return (
    <span className="stints" role="img" aria-label={stints.map((s) => `${TYRES[s.kind]} tyres, laps ${s.first} to ${s.last}`).join("; ")}>
      {stints.map((s) => <i key={s.first} style={{ left: `${((s.first - 1) / total) * 100}%`, width: `${((s.last - s.first + 1) / total) * 100}%`, background: tyreColor(s.kind) }}>{(s.last - s.first) / total > 0.03 ? s.kind : ""}</i>)}
      {at !== undefined && <em style={{ left: `${(at / total) * 100}%` }} />}
      {children}
    </span>
  );
}
/** Sets of tyres from one letter a lap and the laps on which new ones were put on. */
export function stintsOf(tyre: string, fresh: number[]): Stint[] {
  const first = [1, ...fresh.filter((n) => n > 1)];
  return first.map((n, i) => ({ kind: tyre[n - 1], first: n, last: (first[i + 1] ?? tyre.length + 1) - 1, age: 1 }));
}
