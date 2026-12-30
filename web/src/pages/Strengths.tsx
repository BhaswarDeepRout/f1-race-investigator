import { useEffect, useMemo, useState } from "react";
import type { Cars, Kind } from "../lib/data";
import { teamOf } from "../lib/grid";
import { keep, recall, useSettings } from "../lib/settings";
import { carsSay, KINDS, secs, signed } from "../lib/say";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { crewOf, useShows } from "../ui/shows";

/** Dark where the cars are slow, white where they are fast, like the speed wall. */
const COLOR: Record<Kind, string> = { "slow corners": "#b30600", "medium corners": "#ff3b2e", "fast corners": "#ff9c92", straights: "#f7f5f4" };
const MEANS: Record<Kind, string> = { "slow corners": "under 120 km/h", "medium corners": "120 to 200 km/h", "fast corners": "over 200 km/h", straights: "and flat-out bends" };

const TITLE = "Where does each car win time?";
export default function Strengths({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Cars>(shown && `races/${shown.race.id}-cars.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data }: Shown & { data: Cars }) {
  const { year } = race, here = KINDS.filter((k) => data.sections.some((s) => s.kind === k));
  const [team, choose] = useState(() => people.get(recall("driver") ?? "")?.team ?? Object.entries(data.teams).sort((a, b) => b[1].laps - a[1].laps)[0][0]);
  useShows(crewOf(people, [team]), crewOf(people, Object.keys(data.teams)));
  const [kind, look] = useState<Kind>(here[0]), [turn, take] = useState(0), { motion } = useSettings();
  // The kinds of corner light up one after the other, once, and the bars grow with them. A tap ends it.
  useEffect(() => { if (!motion || turn >= here.length) return; const t = setTimeout(() => { take(turn + 1); look(here[(turn + 1) % here.length]); }, 1100); return () => clearTimeout(t); }, [turn, motion]); // eslint-disable-line react-hooks/exhaustive-deps
  const k = KINDS.indexOf(kind), rows = Object.entries(data.teams).map(([name, t]) => ({ name, t, v: t.seconds?.[k] ?? null })).sort((a, b) => (a.v ?? 9) - (b.v ?? 9));
  const most = Math.max(0.1, ...Object.values(data.teams).flatMap((t) => [...(t.seconds ?? []), ...(t.range ?? []).flat()]).map(Math.abs));
  const pieces = useMemo(() => data.sections.map((s) => ({ from: s.start, to: s.end, color: s.kind === kind ? COLOR[s.kind] : "#4b4a52", wide: s.kind === kind ? 11 : 4 })), [data, kind]);
  const strong = useMemo(() => new Set(data.sections.filter((s) => s.kind === kind).flatMap((s) => s.corners)), [data, kind]);
  const { canvas } = useTrack(circuit, pieces, strong, undefined, undefined, { key: kind, way: "swell", ms: 500 });
  const me = data.teams[team], crew = [...people.values()].filter((p) => p.team === team);
  const pick = (name: string) => { choose(name); const d = [...people.values()].find((p) => p.team === name)!; if (people.get(recall("driver") ?? "")?.team !== name) keep("driver", d.code); };
  return (
    <Feature id="strengths" race={race.id} title={TITLE} say={carsSay(team, data)}
      facts={me.seconds && here.map((x) => { const v = me.seconds![KINDS.indexOf(x)]; return { value: `${signed(v)} s`, label: `${team}, ${x}` }; })}
      notes={<details>
        <summary>Every team as a table</summary>
        <div>
          <table>
            <thead><tr><th scope="col">Team</th>{here.map((x) => <th key={x} scope="col">{x[0].toUpperCase() + x.slice(1)}, s a lap</th>)}<th scope="col">Top speed, km/h</th><th scope="col">Clear laps, of clean ones</th></tr></thead>
            <tbody>{Object.entries(data.teams).map(([n, t]) => <tr key={n}><th scope="row">{n}</th>{here.map((x) => <td key={x}>{t.seconds ? signed(t.seconds[KINDS.indexOf(x)]) : "–"}</td>)}<td>{t.top === undefined ? "–" : signed(t.top, 1)}</td><td>{t.laps} of {t.clean}</td></tr>)}</tbody>
          </table>
          <p>All numbers are against the average team, and a minus in seconds is faster. Only laps that began more than {data.clear} seconds behind the car ahead are used, because a lap spent behind another car shows that car. Every such lap is compared with what the field did on the same laps of the race, two laps either way, because cars get lighter and the track changes. A corner reaches 120 m to each side of its slowest point, or halfway to the next one. A numbered bend where the cars lose less than 10 km/h counts as part of a straight.</p>
          <p>The middle car spends {here.map((x) => `${Math.round(data.share[KINDS.indexOf(x)] * 100)}% of the lap ${x === "straights" ? "on straights" : `in ${x}`}`).join(", ")}.</p>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan tall" role="img" aria-label={`The ${race.event} circuit as raced in ${circuit.year}, with its ${kind} in colour`} />
        </div>
        <div className="bars">
          <div className="zoom" role="group" aria-label="Part of the lap">
            {here.map((x) => <button key={x} aria-pressed={x === kind} onClick={() => { take(9); look(x); }}>{x[0].toUpperCase() + x.slice(1)}</button>)}
          </div>
          <p className="cap">{kind[0].toUpperCase() + kind.slice(1)}, {MEANS[kind]}: seconds a lap against the average car. Left is faster. The thin line is the 95% range. Only laps on a clear road count, and the last number says how many.</p>
          <ol style={{ height: rows.length * 42 }}>
            {rows.map(({ name, t, v }, i) => {
              const r = t.range?.[k], X = (s: number) => 50 + (s / most) * 48;
              return (
                <li key={name} style={{ transform: `translateY(${i * 100}%)` }}>
                  <button aria-pressed={name === team} onClick={() => pick(name)} aria-label={`${name}: ${v === null ? "too few laps" : `${secs(v)} a lap ${v < 0 ? "faster" : "slower"} than average in ${kind}, from ${t.laps} laps`}`}>
                    <Plate year={year} team={name} />
                    <span className="axis">
                      {v !== null && <i style={{ left: `${Math.min(50, X(v))}%`, width: `${Math.abs(X(v) - 50)}%`, background: name === team ? "#fff" : teamOf(year, name).main }} />}
                      {r && <em style={{ left: `${X(r[0])}%`, width: `${X(r[1]) - X(r[0])}%` }} />}
                    </span>
                    <b>{v === null ? "too few" : signed(v)}</b><small>{t.laps} {t.laps === 1 ? "lap" : "laps"}</small>
                  </button>
                </li>
              );
            })}
          </ol>
          <p className="crew">{crew.map((p) => <Helmet key={p.code} who={p} number />)}<span>{team}<small>{me.top === undefined ? "" : `Top speed ${signed(me.top, 1)} km/h against the average car. ${me.laps} of ${me.clean} clean laps were on a clear road`}</small></span></p>
        </div>
      </div>
    </Feature>
  );
}
