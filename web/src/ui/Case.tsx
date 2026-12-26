import { useEffect, useMemo, useRef } from "react";
import type { Circuit, StewardCase, Stewards } from "../lib/data";
import { carName, offence, where } from "../lib/cases";
import { personOf, teamOf } from "../lib/grid";
import type { Runner } from "../lib/trackview";
import { Helmet } from "./bits";
import type { Shown } from "./Feature";
import { useTrack } from "./useTrack";

/** Every noted incident of the weekend with a known outcome. The outcome itself is not in the list. */
export function CaseList({ data, people, at, pick }: { data: Stewards; people: Shown["people"]; at: number; pick: (i: number) => void }) {
  const list = useRef<HTMLOListElement>(null);
  // On a phone the list runs sideways, so bring the chosen case into sight without moving the page.
  useEffect(() => { const el = list.current, q = el?.children[at] as HTMLElement | undefined; if (el && q && el.scrollWidth > el.clientWidth) el.scrollLeft = q.offsetLeft - el.offsetLeft - 16; }, [at]);
  return (
    <ol ref={list} className="list" aria-label="Incidents of the weekend">
      {data.cases.map((c, i) => (
        <li key={c.id}>
          <button aria-pressed={i === at} onClick={() => pick(i)}>
            <span className="heads">{c.cars.slice(0, 2).map((x) => x.code && people.get(x.code) && <Helmet key={x.n} who={people.get(x.code)!} />)}</span>
            <span><b>{c.cars.slice(0, 3).map((x) => carName(x)).join(", ")}</b><small>{where(c)}</small></span>
          </button>
        </li>
      ))}
    </ol>
  );
}

const NONE: Runner[] = [];
/** The place of an incident on the real circuit, with the cars of the drivers in it. */
export function CaseMap({ c, circuit, people, year }: { c: StewardCase; circuit: Circuit; people: Shown["people"]; year: number }) {
  const at = c.at, pieces = useMemo(() => (at === null ? [] : [{ from: Math.max(0, at - 0.02), to: Math.min(1, at + 0.02), color: "#ff3b2e", wide: 11 }]), [at]);
  const strong = useMemo(() => new Set(c.turn ? [c.turn] : []), [c.turn]);
  const cars = useMemo<Runner[]>(() => (at === null ? NONE : c.cars.slice(0, 2).flatMap((x, i) => {
    const p = x.code ? people.get(x.code) : undefined;
    return p ? [{ code: p.code, team: teamOf(year, p.team), second: p.second, ghost: false, at: (at + 1 - i * 0.012) % 1 }] : [];
  })), [c, at, people, year]);
  const { canvas } = useTrack(circuit, pieces, strong, undefined, cars);
  return (
    <canvas ref={canvas} className="plan" role="img"
      aria-label={at === null ? `The circuit. The note does not name a turn for ${offence(c.offence)}` : `The circuit, with turn ${c.turn} in red and ${c.cars.map((x) => (x.code ? personOf(year, x.code).last : carName(x))).join(" and ")} there`} />
  );
}
