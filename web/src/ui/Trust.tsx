import type { ReactNode } from "react";
import type { HomeRace } from "../lib/data";
import { FACTS, NOT_A_TEST } from "../lib/facts";
import long from "../lib/features-long.json";
import { personOf } from "../lib/grid";
import { ENTRIES, fan, type Id } from "../lib/groups";
import { nameOfRace } from "../lib/races";
import { featureLink } from "../lib/route";
import { useKept } from "../lib/settings";
import { useData } from "./bits";
import { Longer } from "./Longer";

/** The texts are part of the sealed results, written when the app had three races. The numbers stay theirs, so the page says which races are meant. */
const today = (s: string) => s.replace(/the three races of the app/, "the first three races of the app (São Paulo 2024, Monaco 2025 and Abu Dhabi 2025)").replace("The three races of the app have", "The first three races of the app have").replace("one of the three races,", "one of the races in the app,");

/** Two texts say that no qualifying results of 2026 exist in our source. They do, but only as documents, which nobody had looked for before the test. */
const sourced = (s: string) => s.replace("Our source has no qualifying results for 2026, so", "The ready-made tables of qualifying results in our source end with 2025, so");

/** The check against a known fact, the least it needs, its main weakness, and two related features. */
export default function Trust({ id, race, notes }: { id: Id; race: string; notes?: ReactNode }) {
  const { state } = ENTRIES[id], f = long[id], { tests } = ENTRIES[id], here = (f.here as Record<string, string> | undefined)?.[race], name = nameOfRace(race);
  const it = useData<HomeRace>(`home/${race}.json`), driver = useKept("driver"), team = it?.teams[driver ?? ""];
  const who = it && team ? { driver: personOf(it.year, driver!).last, team, place: name } : { place: name };
  return (
    <section className="block trust">
      <div className="in">
        <h2>How far to trust it</h2>
        <p className={state === "passed" ? "verdict" : "verdict not"}>Its check: <b>{state}</b> <a href="#/how-well">See all 35 checks</a></p>
        {tests && (
          <dl className="twice">
            <div className={tests.locked === "failed" ? "fell" : undefined}><dt>2026, never seen before and used once</dt><dd className="gave">{tests.locked}</dd><dd><Longer about="the test on 2026" text={sourced((f as { tests?: { said: string } }).tests!.said)} /></dd></div>
            <div><dt>2024 and 2025, looked at many times</dt><dd className="gave">{tests.before}</dd><dd><Longer about="the check" text={f.check} /></dd>{here && <dd className="here"><b>{name}:</b> {here}</dd>}</div>
          </dl>
        )}
        {FACTS[id] && (
          <dl className="facts">
            <div className={FACTS[id].answer === "does not agree" ? "fell" : undefined}>
              <dt>Facts of 2026, looked at once</dt><dd className="gave">{FACTS[id].answer}</dd><dd><Longer about="the facts of 2026" text={FACTS[id].said} /></dd><dd className="here"><b>Held against:</b> <Longer about="what it was held against" text={`${FACTS[id].against} ${NOT_A_TEST}`} /></dd>
            </div>
          </dl>
        )}
        <dl className={tests ? "rest" : undefined}>
          {!tests && <div><dt>How it was checked</dt><dd><Longer about="the check" text={f.check} /></dd>{here && <dd className="here"><b>{name}:</b> {here}</dd>}</div>}
          <div><dt>What it needs</dt><dd>{today(f.least)}</dd></div>
          <div className="weak"><dt>Main weakness</dt><dd>{today(f.weakness)}</dd></div>
        </dl>
        {notes && <div className="notes">{notes}</div>}
        <nav className="next" aria-label="Related">
          {(ENTRIES[id].related as Id[]).map((r) => <a key={r} href={featureLink(r, race)}><b>{fan(r, who)}</b><span>{ENTRIES[r].name}</span></a>)}
        </nav>
      </div>
    </section>
  );
}

