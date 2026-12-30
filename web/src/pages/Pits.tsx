import { useState } from "react";
import type { Pits as File, Tyres } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { keep, recall } from "../lib/settings";
import { pitsSay, secs, signed } from "../lib/say";
import { Helmet, Outline, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { StintBar } from "../ui/stints";
import { crewOf, useShows } from "../ui/shows";

const TITLE = "Who lost least in the pit lane?";
const WHY: Record<string, string> = { penalty: "after a penalty", "behind a teammate": "right behind a teammate", "repair or other delay": "repair or other delay", "no time": "no time published", "too quick for new tyres": "too quick for new tyres" };
export default function Pits({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<File>(shown && `races/${shown.race.id}-pits.json`), tyres = useData<Tyres>(shown && `races/${shown.race.id}-tyres.json`);
  return shown && data && tyres ? <Page key={shown.race.id} {...shown} data={data} tyres={tyres} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, people, data, tyres }: Shown & { data: File; tyres: Tyres }) {
  const { year } = race, last = (c: string) => personOf(year, c).last;
  const [team, choose] = useState(() => people.get(recall("driver") ?? "")?.team ?? Object.keys(data.crews)[0]);
  useShows(crewOf(people, [team]), crewOf(people, Object.keys(data.crews)));
  const good = data.stops.filter((s) => s.over !== null).sort((a, b) => a.seconds! - b.seconds!), odd = data.stops.filter((s) => s.over === null), low = Math.floor(Math.min(...good.map((s) => s.seconds!)) - 0.5), high = Math.max(...good.map((s) => s.seconds!));
  const crews = Object.entries(data.crews).sort((a, b) => (a[1].over ?? 9) - (b[1].over ?? 9)), most = Math.max(0.3, ...crews.flatMap(([, c]) => [Math.abs(c.low ?? 0), Math.abs(c.high ?? 0)])), X = (v: number) => 50 + (v / most) * 48;
  const crew = [...people.values()].filter((p) => p.team === team && tyres.stints[p.code]), me = data.crews[team], mine = data.stops.filter((s) => s.team === team);
  const pick = (name: string) => { choose(name); const d = [...people.values()].find((p) => p.team === name); if (d && people.get(recall("driver") ?? "")?.team !== name) keep("driver", d.code); };
  return (
    <Feature id="pits" race={race.id} title={TITLE} say={pitsSay(data, last)}
      facts={[
        { value: data.middle === null ? "–" : `${data.middle.toFixed(1)} s`, label: "Middle stop, pit entry to exit" },
        { value: String(good.length), label: `Normal stops, ${odd.length} left out` },
        { value: me?.over === undefined ? "too few" : `${signed(me.over)} s`, label: `${team}, season before this race` },
        { value: String(mine.length), label: `Stops of ${team} here`, mark: <span className="mark"><Outline id={race.id} /></span> },
      ]}
      notes={<details>
        <summary>How this is worked out</summary>
        <div>
          <p>The time runs from the pit entry line to the pit exit line, so driving through the lane is in it. The source does not say how long a car stood still. Each stop is compared with the middle normal stop of the same race, because pit lanes differ in length.</p>
          <p>A team's figure is its middle stop of the season before this race, without the stops of the race itself, pulled towards the field as if there were 16 ordinary stops more, so that a few lucky stops do not count as skill. At least {data.least} stops are needed. The thin line is the 95% range.</p>
          <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Season before this race, s against the middle</th><th scope="col">95% range</th><th scope="col">Stops</th></tr></thead>
            <tbody>{crews.map(([n, c]) => <tr key={n}><th scope="row">{n}</th><td>{c.over === undefined ? "too few" : signed(c.over)}</td><td>{c.over === undefined ? "–" : `${signed(c.low!)} to ${signed(c.high!)}`}</td><td>{c.stops}</td></tr>)}</tbody>
          </table>
        </div>
      </details>}>
      <div className="split pits">
        <div className="bars">
          <h2 className="sub">This race</h2>
          <p className="cap">Seconds from pit entry to pit exit. Bars start at {low}.</p>
          <ol className="lane">
            {good.map((s) => <li key={`${s.code}${s.lap}`}><button aria-pressed={s.team === team} onClick={() => pick(s.team)} aria-label={`${last(s.code)}, lap ${s.lap}: ${s.seconds} seconds`}>
              <Helmet who={people.get(s.code)!} /><Plate year={year} team={s.team} /><small>lap {s.lap}</small><span className="axis"><i style={{ left: 0, "--long": `${Math.round((s.seconds! - low) * 260)}ms`, width: `${((s.seconds! - low) / (high - low)) * 100}%`, background: s.team === team ? "#fff" : teamOf(year, s.team).main } as React.CSSProperties} /></span><b>{s.seconds!.toFixed(1)}</b>
            </button></li>)}
          </ol>
          {odd.length > 3 ? <details className="odd"><summary>{odd.length} stops not counted</summary><p className="cap">{odd.map((s) => `${last(s.code)} on lap ${s.lap}${s.seconds ? `, ${s.seconds.toFixed(1)} s` : ""} (${WHY[s.why] ?? s.why})`).join("; ")}.</p></details> : odd.length > 0 && <p className="cap">Not counted: {odd.map((s) => `${last(s.code)} on lap ${s.lap}${s.seconds ? `, ${s.seconds.toFixed(1)} s` : ""} (${WHY[s.why] ?? s.why})`).join("; ")}.</p>}
        </div>
        <div className="bars season">
          <h2 className="sub">The season before this race</h2>
          {crews.every(([, c]) => c.over === undefined) ? <p className="cap">Too early in the season: no team has enough stops yet.</p> : <>
          <p className="cap">Against the middle stop of each race. Left loses less time.</p>
          <ol style={{ height: crews.length * 42 }}>
            {crews.map(([name, c], i) => <li key={name} style={{ transform: `translateY(${i * 100}%)` }}><button aria-pressed={name === team} onClick={() => pick(name)} aria-label={`${name}: ${c.over === undefined ? "too few stops" : `${secs(c.over)} ${c.over < 0 ? "less" : "more"} than the middle, from ${c.stops} stops`}`}>
              <Plate year={year} team={name} /><span className="axis">{c.over !== undefined && <><i style={{ left: `${Math.min(50, X(c.over))}%`, width: `${Math.abs(X(c.over) - 50)}%`, background: name === team ? "#fff" : teamOf(year, name).main }} /><em style={{ left: `${X(c.low!)}%`, width: `${X(c.high!) - X(c.low!)}%` }} /></>}</span><b>{c.over === undefined ? "–" : signed(c.over)}</b><small>{c.stops}</small>
            </button></li>)}
          </ol>
          </>}
          <h2 className="sub">{team}'s strategy</h2>
          <div className="sets">{crew.map((p) => <p key={p.code}><Helmet who={p} /><b>{p.code}</b><StintBar stints={tyres.stints[p.code]} total={tyres.total} /></p>)}</div>
          <p className="cap">{mine.length ? mine.map((s) => `${last(s.code)} came in on lap ${s.lap}${s.seconds ? ` (${s.seconds.toFixed(1)} s)` : ""}`).join(", ") : "No tyre stops in this race"}.</p>
        </div>
      </div>
    </Feature>
  );
}
