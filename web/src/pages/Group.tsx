import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import type { Circuit, HomeRace } from "../lib/data";
import { personOf } from "../lib/grid";
import { ENTRIES, fan, featuresOf, nameOf, oneDriver, turn, word, type Id, type Shows } from "../lib/groups";
import { useRace } from "../ui/useRace";
import { featureLink, groupLink, type Group } from "../lib/route";
import { hint, hinted, keep, recall, useKept } from "../lib/settings";
import { Helmet, lineUpOf, Outline, pathOf, useData } from "../ui/bits";
import { nameOfRace, raceOf, raceOfDay } from "../lib/races";
import { RacePicker } from "../ui/RacePicker";
import { Inside } from "../ui/Feature";
import { FEATURES } from "../ui/pages";
import { ReplayPanel } from "../ui/ReplayPanel";
import { Mark } from "../ui/Mark";
import { Tell, useShows } from "../ui/shows";

const ABOUT: Record<Group, string> = {
  incidents: "What was noted, how such cases usually end, and what a slow lap can show.",
  drivers: "Who was quick, who lost time, and where on the lap it happened.",
  constructors: "Which car was quick where, who stopped well, and what changed over a season.",
  races: "Who was where, when the race turned, and what another plan would have done.",
};

export default function GroupPage({ group, race }: { group: Group; race: string | null }) {
  const id = raceOf(race)?.id ?? raceOf(recall("race"))?.id ?? raceOfDay();
  const it = useData<HomeRace>(`home/${id}.json`), mine = useKept("driver"), kept = hinted("driver") ? null : mine, [round, again] = useState(0);
  useEffect(() => { keep("race", id); }, [id]);
  useEffect(() => { document.title = `${nameOf(group)} | Race Investigator`; }, [group]);
  const all = featuresOf(group), [first, ...rest] = turn(group, id), place = nameOfRace(id)!;
  // The whole page is about one driver, and the feature that opens it has the last word.
  const opener = `${first} ${id} ${round}`, [told, tell] = useState<{ by: string; shows: Shows } | null>(null), say = useCallback((shows: Shows) => tell({ by: opener, shows }), [opener]);
  const shows = told?.by === opener ? told.shows : null, code = it ? oneDriver(kept && it.teams[kept] ? kept : it.climb.code, shows, it.teams) : null;
  if (code) hint("driver", code);
  const choice = it ? Object.keys(it.teams).filter((c) => !shows?.able.length || shows.able.includes(c)).concat(code && !it.teams[code] ? [code] : []) : [], who = it && code ? { driver: personOf(it.year, code).last, team: it.teams[code] ?? it.also?.[code], place } : { place };
  const people = useMemo(() => (it ? lineUpOf(it) : null), [it]);
  return (
    <>
      <header className="banner">
        <Drawn key={id} id={id} />
        <div className="in">
          <div>
            <h1>{nameOf(group)}</h1>
            <p>{ABOUT[group]}</p>
          </div>
          <RacePicker chosen={id} choose={(r) => { location.hash = groupLink(group, r); }} />
        </div>
      </header>
      <section className="in opens" aria-label={`${ENTRIES[first].name}, ${place}`}>
        <Suspense fallback={<div className="wait" role="status"><Outline id={id} />Loading</div>}><Inside.Provider value><Tell.Provider value={say}>{it && <Opener key={opener} id={first} race={id} />}</Tell.Provider></Inside.Provider></Suspense>
        <div className="tail">
          <a className="b" href={featureLink(first, id)}>Open {/^[A-Z][a-z]/.test(ENTRIES[first].name) ? ENTRIES[first].name[0].toLowerCase() + ENTRIES[first].name.slice(1) : ENTRIES[first].name}</a>
          <p><Mark of={ENTRIES[first].result} />Its check: <b>{ENTRIES[first].state}</b></p>
          <p className="quiet">The feature that opens this page changes from race to race.</p>
        </div>
      </section>
      <section className="asks">
        <div className="in">
          <div>
            <h2>Ask {place.replaceAll(" ", "\u00a0")}</h2>
            {it && people && code && <label className="versus"><Helmet who={people.get(code)!} number /><span>About</span>
              <select value={code} onChange={(e) => { keep("driver", e.target.value); again(round + 1); }}>{choice.map((c) => [personOf(it.year, c).last, c]).sort().map(([last, c]) => <option key={c} value={c}>{last}</option>)}</select></label>}
          </div>
          <ul>{rest.slice(0, 4).map((f) => <li key={f}><a href={featureLink(f, id)} onClick={() => { if (code && /\{(driver|team)\}/.test(ENTRIES[f].fan)) keep("driver", code); }}>{fan(f, who)}</a></li>)}</ul>
        </div>
      </section>
      <section className="in block every">
        <h2>All {word(all.length)}</h2>
        <ul>{all.map((f) => <li key={f}><a href={featureLink(f, id)}><b>{ENTRIES[f].name}</b><span>{ENTRIES[f].question}</span><small><Mark of={ENTRIES[f].result} />{ENTRIES[f].state}</small></a></li>)}</ul>
      </section>
    </>
  );
}

/** The circuit of the weekend draws itself across the red band when the race changes. */
function Drawn({ id }: { id: string }) {
  const c = useData<Circuit>(`circuits/${id}.json`);
  return <svg className="drawing" viewBox="0 0 640 360" aria-hidden="true">{c && <path d={pathOf(c.points, 640, 360, 16, 2)} pathLength={1} />}</svg>;
}

function Opener({ id, race }: { id: Id; race: string }) {
  const none = useMemo(() => new URLSearchParams(), []);
  if (id === "replay") return <OpenReplay race={race} />;
  const One = FEATURES[id];
  return <One race={race} query={none} />;
}

function OpenReplay({ race }: { race: string }) {
  const circuit = useData<Circuit>(`circuits/${race}.json`), it = useData<HomeRace>(`home/${race}.json`);
  return <OpenRace race={race} circuit={circuit} it={it} />;
}
function OpenRace({ race, circuit, it }: { race: string; circuit: Circuit | null; it: HomeRace | null }) {
  const { file, engine, whole } = useRace(race, 0);
  const [picked, pick] = useState<string | null>(() => recall("driver"));
  const code = engine && it ? (picked && engine.codes.includes(picked) ? picked : it.climb.code) : null;
  useShows([code], engine?.codes ?? []);
  return (
    <div className="feature">
      <h2 className="title">Who was where?</h2>
      <p className="lead said">Press play, or move along the line below the map. Pick a driver to follow.</p>
      {file && circuit && engine && it && code
        ? <ReplayPanel file={file} circuit={circuit} engine={engine} whole={whole} begin={0} picked={code} pick={(c) => { pick(c); keep("driver", c); }} />
        : <div className="rep"><div className="wait" style={{ gridColumn: "1 / -1", height: 686 }} role="status">Loading the race</div></div>}
    </div>
  );
}
