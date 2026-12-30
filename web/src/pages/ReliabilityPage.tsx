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

const laps = (n: number) => `${n} ${n === 1 ? "lap" : "laps"}`;
const TITLE = "How often does a car break down?", COLOR: Record<End, string> = { finished: "#6a6972", disqualified: "#36363d", mechanical: "#ff3b2e", crash: "#ffd21f", other: "#ff9c92", unknown: "#ff9c92", "did not start": "#36363d" };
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
  const cars = useMemo<Runner[]>(() => stopped.flatMap((c) => { const p = people.get(c.drv); return p ? [{ code: c.drv, team: teamOf(year, p.team), second: p.second, ghost: false, from: 0, at: Math.min(0.99, c.laps / data.laps) }] : []; }), [data, people, year]); // eslint-disable-line react-hooks/exhaustive-deps
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, [58, 34], cars, { key: race.id, ms: 1600 });
  return (
    <Feature id="reliability" race={race.id} title={TITLE} say={reliabilitySay(data, team, last)}
      facts={[{ value: `${stopped.length} of ${started.length}`, label: "Cars that started this race and stopped" }, { value: out.filter((c) => c.end === "mechanical").length, label: "Of them, stopped because the car failed" },
        { value: `${t.failures} of ${t.starts}`, label: `${team}: starts since ${data.since} that a failure ended` }, { value: pc(100 * data.field, 0), label: "Chance to fail for every car, the average of all teams" }]}
      notes={<details>
        <summary>What counts as a failure, why all teams get the same chance, and a table</summary>
        <div>
          <p>The reasons come from F1DB, as on the race report. Up to 2023 the published results also name a cause, and the two agree for {data.reasons.same} of {data.reasons.stops} stops. A failure means that a part of the car, or something mechanical, is named. Crashes and contact are counted apart, and so are punctures, illness and an empty tank.</p>
          <p>Teams with more failures in the past did not fail more often afterwards, as far as could be shown. So every car gets the average of all teams, and a team's own record is shown only as what happened.</p>
          <p>A record covers this season before the race and the two seasons before it. Its range shows how much luck there is in so few failures.</p>
          <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Starts since {data.since}</th><th scope="col">Failed</th><th scope="col">Crashed</th><th scope="col">Share that failed</th><th scope="col">95% range</th></tr></thead>
            <tbody>{names.map((n) => { const q = data.teams[n]; return <tr key={n}><th scope="row">{n}</th><td>{q.starts}</td><td>{q.failures}</td><td>{q.crashes}</td><td>{pc(100 * q.share, 0)}</td><td>{pc(100 * q.low, 0)} to {pc(100 * q.high, 0)}</td></tr>; })}</tbody>
          </table>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan" role="img" aria-label={stopped.length ? `Where in the race cars stopped: ${stopped.map((c) => `${last(c.drv)}, ${laps(c.laps)}`).join("; ")}` : "The circuit. No car stopped"} />
          <p className="cap">{cars.length ? "Once around the circuit stands for the whole race. Each car stands where its race ended, not at the real place on the track." : "No car stopped in this race."}</p>
          <h3 className="sub">Starts since {data.since} that a failure ended</h3>
          <ol className="shares">{names.map((n) => { const q = data.teams[n]; return <li key={n}><button aria-pressed={n === team} onClick={() => pick(n)} aria-label={`${n}: ${pc(100 * q.share, 0)}, range ${pc(100 * q.low, 0)} to ${pc(100 * q.high, 0)}`}><Plate year={year} team={n} /><span className="range"><i style={{ left: `${(q.low / most) * 100}%`, width: `${((q.high - q.low) / most) * 100}%` }} /><em style={{ left: `${(q.share / most) * 100}%` }} /><u style={{ left: `${(data.field / most) * 100}%` }} /></span><b>{pc(100 * q.share, 0)}</b></button></li>; })}</ol>
          <p className="cap">What happened, not a forecast. The dot is a team's own share, the bar its 95% range. The thin line is the average of all teams, {pc(100 * data.field, 0)}, which every car gets as its chance.</p>
        </div>
        <div className="bars">
          <h3 className="sub">How far each car got</h3>
          <p className="cap">Laps out of {data.laps}. {out.some((c) => c.end === "mechanical") ? " Red: the car failed." : ""}{out.some((c) => c.end === "crash") ? " Yellow: a crash or contact." : ""}{out.some((c) => c.end === "unknown" || c.end === "other") ? " Light red: another or no known reason." : ""}</p>
          <ol className="lane far">{data.cars.map((c) => { const p = people.get(c.drv); return <li key={c.drv}><button aria-pressed={c.team === team} onClick={() => pick(c.team)} aria-label={`${last(c.drv)}: ${laps(c.laps)}. ${WHY[c.end]}${c.why ? `: ${c.why}` : ""}`}>{p ? <Helmet who={p} /> : <span />}<b>{c.drv}</b><span className="axis"><i style={{ left: 0, width: ran ? `${(c.laps / data.laps) * 100}%` : "0%", background: COLOR[c.end] }} /></span><small>{c.end === "did not start" ? "no start" : c.end === "disqualified" ? "disq." : c.laps}</small></button></li>; })}</ol>
          <div className="cta"><a className="b dark" href={replayLink(race.id, stopped.length ? { lap: Math.max(1, stopped[stopped.length - 1].laps) } : {})}>{stopped.length ? "Watch the first stop" : "Watch the race"}</a></div>
        </div>
      </div>
    </Feature>
  );
}
