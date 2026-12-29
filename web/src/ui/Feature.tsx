import { createContext, useContext, useEffect, useMemo, useRef, type ReactNode } from "react";
import features from "../lib/features.json";
import type { Circuit, HomeRace, Pace } from "../lib/data";
import { personOf } from "../lib/grid";
import { ENTRIES, fan, type Id } from "../lib/groups";
import { featureLink, type Page } from "../lib/route";
import { lapAndPaceSay } from "../lib/say";
import { keep, recall, useKept } from "../lib/settings";
import { nameOfRace, raceOf, raceOfDay } from "../lib/races";
import { lineUp, Outline, useData } from "./bits";
import { RacePicker } from "./RacePicker";

/** One line under two compared laps: what true race pace over the whole race says about the same two drivers. */
export function PaceNote({ race, year, a, b, gap }: { race: string; year: number; a: string; b: string; gap: number }) {
  const pace = useData<Pace>(`races/${race}-pace.json`);
  return pace && a !== b ? <p className="cap pace-note">{lapAndPaceSay(a, b, gap, pace, (c) => personOf(year, c).last)}</p> : null;
}

export type Shown = { race: HomeRace; circuit: Circuit; people: ReturnType<typeof lineUp> };
/** True where a feature runs inside the page of its group: without the choice of a race, the red band and the check, which its own page has. */
export const Inside = createContext(false);
const start = (race: string | null) => raceOf(race)?.id ?? raceOf(recall("race"))?.id ?? raceOfDay();

/** What every feature page needs: the race, its circuit as raced that year, and everyone in it. */
export function useShown(race: string | null): Shown | null {
  const id = start(race), it = useData<HomeRace>(`home/${id}.json`), circuit = useData<Circuit>(`circuits/${id}.json`);
  const people = useMemo(() => (it ? lineUp(it.year, it.teams) : null), [it]);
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
  const fell = tests?.locked === "failed" && <p className="warned fell"><b>Failed on 2026</b><span>{tests.line}</span></p>, careful = warn && <p className="warned"><b>Caution</b><span>{warn}</span></p>;
  if (inside) return <div className="feature" ref={page}><h2 className="title">{title}</h2>{words}{fell}{careful}{children}</div>;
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
        {careful}
        {children}
      </div>
      {facts && (
        <div className="strip">
          <div className="in">{facts.map((x) => <div key={x.label}><b>{x.value}</b><span>{x.label}</span>{x.mark}</div>)}</div>
        </div>
      )}
      <Trust id={id} race={at} notes={notes} />
    </>
  );
}

/** The check against a known fact, the least it needs, its main weakness, and two related features. */
export function Trust({ id, race, notes }: { id: Id; race: string; notes?: ReactNode }) {
  const f = features[id], { tests } = ENTRIES[id], here = (f.here as Record<string, string>)[race], name = nameOfRace(race);
  const it = useData<HomeRace>(`home/${race}.json`), driver = useKept("driver"), team = it?.teams[driver ?? ""];
  const who = it && team ? { driver: personOf(it.year, driver!).last, team, place: name } : { place: name };
  return (
    <section className="block trust">
      <div className="in">
        <h2>How far to trust it</h2>
        <p className={f.state === "passed" ? "verdict" : "verdict not"}>Its check: <b>{f.state}</b> <a href="#/how-well">See all 35 checks</a></p>
        {tests && (
          <dl className="twice">
            <div className={tests.locked === "failed" ? "fell" : undefined}><dt>2026, never seen before and used once</dt><dd className="gave">{tests.locked}</dd><dd>{tests.said}</dd></div>
            <div><dt>2024 and 2025, looked at many times</dt><dd className="gave">{tests.before}</dd><dd>{f.check}</dd>{here && <dd className="here"><b>{name}:</b> {here}</dd>}</div>
          </dl>
        )}
        <dl className={tests ? "rest" : undefined}>
          {!tests && <div><dt>How it was checked</dt><dd>{f.check}</dd>{here && <dd className="here"><b>{name}:</b> {here}</dd>}</div>}
          <div><dt>What it needs</dt><dd>{f.least}</dd></div>
          <div className="weak"><dt>Main weakness</dt><dd>{f.weakness}</dd></div>
        </dl>
        {notes && <div className="notes">{notes}</div>}
        <nav className="next" aria-label="Related">
          {(f.related as Id[]).map((r) => <a key={r} href={featureLink(r, race)}><b>{fan(r, who)}</b><span>{ENTRIES[r].name}</span></a>)}
        </nav>
      </div>
    </section>
  );
}

/** The title and the circuit come first, then the data. */
export function Loading({ race, title }: { race: string | null; title: string }) {
  const wait = <div className="wait" role="status"><Outline id={start(race)} />Loading</div>;
  if (useContext(Inside)) return <div className="feature"><h2 className="title">{title}</h2>{wait}</div>;
  return <div className="in page feature"><div className="head"><h1 className="title">{title}</h1></div>{wait}</div>;
}
