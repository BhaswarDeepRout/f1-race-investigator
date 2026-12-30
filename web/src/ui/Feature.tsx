import { createContext, lazy, Suspense, useContext, useEffect, useMemo, useRef, type ReactNode } from "react";
import type { Circuit, HomeRace, Pace } from "../lib/data";
import { personOf } from "../lib/grid";
import { ENTRIES } from "../lib/groups";
import { featureLink, type Page } from "../lib/route";
import { lapAndPaceSay } from "../lib/say";
import { keep, recall } from "../lib/settings";
import { raceOf, raceOfDay, untimedSay } from "../lib/races";
import { lineUpOf, Outline, useData } from "./bits";
import { RacePicker } from "./RacePicker";

/** One line under two compared laps: what true race pace over the whole race says about the same two drivers. */
export function PaceNote({ race, year, a, b, gap }: { race: string; year: number; a: string; b: string; gap: number }) {
  const pace = useData<Pace>(`races/${race}-pace.json`);
  return pace && a !== b ? <p className="cap pace-note">{lapAndPaceSay(a, b, gap, pace, (c) => personOf(year, c).last)}</p> : null;
}

/** The long texts are far down on the page, so they are loaded after it. */
export const Trust = lazy(() => import("./Trust"));
export type Shown = { race: HomeRace; circuit: Circuit; people: ReturnType<typeof lineUpOf> };
/** True where a feature runs inside the page of its group: without the choice of a race, the red band and the check, which its own page has. */
export const Inside = createContext(false);
const start = (race: string | null) => raceOf(race)?.id ?? raceOf(recall("race"))?.id ?? raceOfDay();

/** What every feature page needs: the race, its circuit as raced that year, and everyone in it. */
export function useShown(race: string | null): Shown | null {
  const id = start(race), it = useData<HomeRace>(`home/${id}.json`), circuit = useData<Circuit>(`circuits/${id}.json`);
  const people = useMemo(() => (it ? lineUpOf(it) : null), [it]);
  return it && circuit && people ? { race: it, circuit, people } : null;
}

/** The frame of a feature page: question, answer in words, the feature itself, a red band with facts, and how far to trust it. */
export function Feature({ id, race, title, say, children, facts, notes, warn }: {
  id: Page; race: string | null; title: string; say: ReactNode; warn?: string; children: ReactNode; facts?: { value: ReactNode; label: string; mark?: ReactNode }[]; notes?: ReactNode;
}) {
  const at = start(race), f = ENTRIES[id], { tests } = f, inside = useContext(Inside), page = useRef<HTMLDivElement>(null), chosen = useRef("");
  useEffect(() => {
    // On a phone a row of buttons can be wider than the screen: bring the chosen one into view when the choice changes.
    const on = [...page.current!.querySelectorAll<HTMLElement>('.zoom button[aria-pressed="true"]')], now = on.map((b) => b.textContent).join("|");
    if (now === chosen.current) return;
    chosen.current = now;
    for (const b of on) { const row = b.parentElement!; if (row.scrollWidth > row.clientWidth) row.scrollLeft += b.getBoundingClientRect().left - row.getBoundingClientRect().left - (row.clientWidth - b.offsetWidth) / 2; }
  });
  useEffect(() => { keep("race", at); }, [at]);
  useEffect(() => { if (!inside) document.title = `${f.name} | Race Investigator`; }, [f, inside]);
  const words = <p className="lead said" aria-live="polite">{typeof say === "string" ? say.replace(/(\d) (s|laps?|km\/h)\b/g, "$1\u00a0$2") : say}</p>;
  const fell = tests?.locked === "failed" && <p className="warned fell"><b>Failed on 2026</b><span>{tests.line}</span></p> || f.lost && <p className="warned fell"><b>Missed its limit on 2026</b><span>{f.lost}</span></p>, careful = warn && <p className="warned"><b>Caution</b><span>{warn}</span></p>;
  const gone = untimedSay(id, at), less = gone && <p className="warned"><b>Missing</b><span>{gone}</span></p>;
  if (inside) return <div className="feature" ref={page}><h2 className="title">{title}</h2>{words}{fell}{less}{careful}{children}</div>;
  return (
    <>
      <div className="in page feature" ref={page}>
        <div className="head">
          <div>
            <h1 className="title">{title}</h1>
            {words}
          </div>
          <RacePicker chosen={at} choose={(r) => { location.hash = featureLink(id, r); }} />
        </div>
        {fell}
        {less}
        {careful}
        {children}
      </div>
      {facts && (
        <div className="strip">
          <div className="in">{facts.map((x) => <div key={x.label}><b>{x.value}</b><span>{x.label}</span>{x.mark}</div>)}</div>
        </div>
      )}
      <Suspense fallback={<div className="block" style={{ minHeight: 700 }} />}><Trust id={id} race={at} notes={notes} /></Suspense>
    </>
  );
}

/** The title and the circuit come first, then the data. */
export function Loading({ race, title }: { race: string | null; title: string }) {
  const wait = <div className="wait" role="status"><Outline id={start(race)} />Loading</div>;
  if (useContext(Inside)) return <div className="feature"><h2 className="title">{title}</h2>{wait}</div>;
  return <div className="in page feature"><div className="head"><h1 className="title">{title}</h1></div>{wait}</div>;
}
