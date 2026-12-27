import { useEffect, useMemo, useState } from "react";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { pc, reliabilitySay, WHY, type End, type Reliability } from "../lib/season";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTeam } from "../ui/Season";
import { useTrack } from "../ui/useTrack";

const TITLE = "How often do a team's cars stop?", COLOR: Record<End, string> = { finished: "#6a6972", disqualified: "#36363d", mechanical: "#ff9c92", crash: "#ffd21f", other: "#ff9c92", unknown: "#ff3b2e", "did not start": "#36363d" };
export default function ReliabilityPage({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Reliability>(shown && `races/${shown.race.id}-reliability.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Reliability; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c)?.last ?? c, { motion } = useSettings(), names = Object.keys(data.teams).sort((a, b) => data.teams[a].share - data.teams[b].share), [team, pick] = useTeam(people, names, query.get("t")), t = data.teams[team];
  const [ran, run] = useState(!motion);
  useEffect(() => { if (!motion) return; const k = setTimeout(() => run(true), 400); return () => clearTimeout(k); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const out = data.cars.filter((c) => c.end !== "finished"), stopped = out.filter((c) => c.end !== "did not start" && c.end !== "disqualified"), started = data.cars.filter((c) => c.end !== "did not start"), most = Math.max(...names.map((n) => data.teams[n].high));
  // Once around the circuit stands for the whole race, so every car that stopped stands at its share of the distance.
  const cars = useMemo<Runner[]>(() => stopped.flatMap((c) => { const p = people.get(c.drv); return p ? [{ code: c.drv, team: teamOf(year, p.team), second: p.second, ghost: false, at: Math.min(0.99, c.laps / data.laps) }] : []; }), [data, people, year]); // eslint-disable-line react-hooks/exhaustive-deps
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, [58, 34], cars), named = Object.values(data.named).reduce((a, b) => a + b, 0);
  return (
    <Feature id="reliability" race={race.id} title={TITLE} say={reliabilitySay(data, team, last)}
      facts={[{ value: `${stopped.length} of ${started.length}`, label: "Cars that started this race and stopped" }, { value: `${t.season.starts - t.season.finished - t.season.disqualified} of ${t.season.starts}`, label: `${team}: starts that ended early in ${year} before this race` },
        { value: `${pc(100 * t.low, 0)}–${pc(100 * t.high, 0)}`, label: `Range for each ${team} car` }, { value: pc(100 * data.field, 0), label: "Average of all teams" }]}
      notes={<details>
        <summary>What counts, why no cause is given, and all teams as a table</summary>
        <div>
          <p>Up to 2023 the published results name a cause for most cars that stopped. Of {named} stops from 2019 to 2023, {data.named.mechanical} were called a failed part, {data.named.crash} a crash or its damage, {data.named.other} something else, and {data.named.unknown} had no cause. For 2024 and 2025 they only say "Retired". So this page writes "reason unknown", unless the race director noted a collision with the car in its last laps.</p>
          <p>The race director notes only few crashes in that way, so some stops with an unknown reason were crashes too. A stop is not proof that a car broke down.</p>
          <p>The share covers this season before the race and the season before it. It is pulled towards the average of all teams, as if there were {data.hold} starts more, because a few stops can be bad luck.</p>
          <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Starts since {data.since}</th><th scope="col">Stopped</th><th scope="col">Share</th><th scope="col">95% range</th></tr></thead>
            <tbody>{names.map((n) => { const q = data.teams[n]; return <tr key={n}><th scope="row">{n}</th><td>{q.starts}</td><td>{q.stops}</td><td>{pc(100 * q.share, 0)}</td><td>{pc(100 * q.low, 0)} to {pc(100 * q.high, 0)}</td></tr>; })}</tbody>
          </table>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan" role="img" aria-label={stopped.length ? `Where in the race cars stopped: ${stopped.map((c) => `${last(c.drv)}, ${c.laps} laps`).join("; ")}` : "The circuit. No car stopped"} />
          <p className="cap">{cars.length ? "Once around the circuit stands for the whole race. Each car stands where its race ended, not at the real place on the track." : "No car stopped in this race."}</p>
          <h3 className="sub">Chance to stop, for each car</h3>
          <ol className="shares">{names.map((n) => { const q = data.teams[n]; return <li key={n}><button aria-pressed={n === team} onClick={() => pick(n)} aria-label={`${n}: ${pc(100 * q.share, 0)}, range ${pc(100 * q.low, 0)} to ${pc(100 * q.high, 0)}`}><Plate year={year} team={n} /><span className="range"><i style={{ left: `${(q.low / most) * 100}%`, width: `${((q.high - q.low) / most) * 100}%` }} /><em style={{ left: `${(q.share / most) * 100}%` }} /><u style={{ left: `${(data.field / most) * 100}%` }} /></span><b>{pc(100 * q.share, 0)}</b></button></li>; })}</ol>
          <p className="cap">The dot is the share, the bar its 95% range, and the thin line the average of all teams.</p>
        </div>
        <div className="bars">
          <h3 className="sub">How far each car got</h3>
          <p className="cap">Laps out of {data.laps}. Red: stopped, reason unknown.{out.some((c) => c.end === "crash") ? " Yellow: stopped after a noted collision." : ""}</p>
          <ol className="lane far">{data.cars.map((c) => { const p = people.get(c.drv); return <li key={c.drv}><button aria-pressed={c.team === team} onClick={() => pick(c.team)} aria-label={`${last(c.drv)}: ${c.laps} laps. ${WHY[c.end]}`}>{p ? <Helmet who={p} /> : <span />}<b>{c.drv}</b><span className="axis"><i style={{ left: 0, width: ran ? `${(c.laps / data.laps) * 100}%` : "0%", background: COLOR[c.end] }} /></span><small>{c.end === "did not start" ? "no start" : c.end === "disqualified" ? "disq." : c.laps}</small></button></li>; })}</ol>
          <div className="cta"><a className="b dark" href={replayLink(race.id, stopped.length ? { lap: Math.max(1, stopped[stopped.length - 1].laps) } : {})}>{stopped.length ? "Watch the first stop" : "Watch the race"}</a></div>
        </div>
      </div>
    </Feature>
  );
}
