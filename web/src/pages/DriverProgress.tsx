import { useMemo } from "react";
import type { Progress } from "../lib/data";
import { progressSay, side } from "../lib/drivers";
import { lastOf, teamOf } from "../lib/grid";
import { secs } from "../lib/say";
import type { Runner } from "../lib/trackview";
import { useData } from "../ui/bits";
import { slowed } from "../lib/season";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "Is a driver getting closer to the teammate?", W = 1000, H = 330, LAPS = 10;
const pct = (v: number) => `${v < 0 ? "−" : "+"}${Math.abs(v).toFixed(2)}%`;
export default function DriverProgress({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Progress>(shown && `races/${shown.race.id}-progress.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Progress; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => lastOf(year, c), codes = [...people.keys()].filter((c) => data.drivers[c] && (data.drivers[c].seasons.length || data.drivers[c].here.length));
  const [code, pick] = useDriver(codes, query.get("d")), d = data.drivers[code], here = d.here[0], now = d.seasons.find((s) => s.year === year);
  const most = Math.max(0.3, ...d.seasons.flatMap((s) => [Math.abs(s.low), Math.abs(s.high), Math.abs(s.said ?? 0)])) * 1.08, X = (i: number) => ((i + 0.5) / d.seasons.length) * W, Y = (v: number) => H / 2 + (v / most) * (H / 2);
  // After ten laps at this race's pace, the quicker teammate is this far ahead on the real circuit.
  const cars = useMemo<Runner[]>(() => {
    if (!here) return [];
    const [a, b] = [people.get(code)!, people.get(here.mate)!], lead = Math.min(0.45, (Math.abs(here.gap) / 100) * LAPS), ahead = here.gap < 0;
    return [a, b].map((p) => ({ code: p.code, team: teamOf(year, p.team), second: p.second, ghost: false, from: 0.02, at: (p.code === code) === ahead ? 0.02 + lead : 0.02 }));
  }, [here, code, people, year]);
  const pieces = useMemo(() => (cars.length ? [{ from: 0.02, to: Math.max(...cars.map((c) => c.at)), color: "#ff3b2e", wide: 9 }] : []), [cars]), none = useMemo(() => new Set<string>(), []);
  const { canvas } = useTrack(circuit, pieces, none, undefined, cars, { key: code, ms: 1200 }), metres = here ? Math.round(((Math.abs(here.gap) / 100) * LAPS * circuit.length) / 10) * 10 : 0;
  return (
    <Feature id="progress" race={race.id} title={TITLE} say={progressSay(data, code, year, last)} warn={slowed(race.id)}
      facts={[{ value: now ? `${now.gap < 0 ? "−" : "+"}${Math.abs(now.gap).toFixed(2)}%` : "–", label: `${year}, against the teammate. Minus is quicker` }, { value: here ? secs(here.gap_s) : "–", label: here ? `A lap ${here.gap < 0 ? "quicker" : "slower"} than ${last(here.mate)} in this race` : "Too few laps to compare in this race" },
        now && now.said !== null ? { value: pct(now.said), label: `What the earlier seasons say about ${year}, if no driver ever changed` } : { value: d.seasons.length, label: `Seasons with at least ${data.least} races to compare` }]}
      notes={<details>
        <summary>Every season as a table, and how it is worked out</summary>
        <div>
          <table>
            <thead><tr><th scope="col">Season</th><th scope="col">Against</th><th scope="col">Middle race</th><th scope="col">95% range</th><th scope="col">Races</th><th scope="col">If nobody changed</th></tr></thead>
            <tbody>{d.seasons.map((s) => <tr key={s.year}><th scope="row">{s.year}</th><td>{s.mates.map(last).join(", ")}</td><td>{side(s.gap)}</td><td>{s.low.toFixed(2)} to {s.high.toFixed(2)}</td><td>{s.races}</td><td>{s.said === null ? "–" : side(s.said)}</td></tr>)}</tbody>
          </table>
          <p>Each race gives one figure: the difference in true race pace to the teammate, with tyres, fuel, track and traffic taken out, in percent of the lap time. Both need at least {data.used} usable laps. The range comes from drawing whole races again.</p>
          <p>The teammate changes too. So all pairs of teammates since 2018 are solved at once: who beat whom, and by how much, says how strong each driver was. Each driver keeps one level for all seasons. From that comes what the earlier seasons say about the next one.</p>
          <p>We also tried levels that move from season to season. They were not clearly better, so this page uses the simpler version and claims no progress.</p>
          <p>It needs drivers who change teams, because they link the teammates. It cannot see when a car suits one of the two better.</p>
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={pick} />
        <div className="pad seasons">
          {d.seasons.length ? <>
            <div className="plot trace-in" key={code}>
              <span className="up">Quicker than the teammate</span><span className="down">Slower than the teammate</span>
              <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={d.seasons.map((s) => `${s.year}: ${side(s.gap)}`).join(". ")}>
                <rect x="0" y="0" width={W} height={H / 2} fill="#1d0403" />
                <line x1="0" x2={W} y1={H / 2} y2={H / 2} stroke="#a3a1a6" vectorEffect="non-scaling-stroke" />
                {d.seasons.map((s, i) => <line key={s.year} x1={X(i)} x2={X(i)} y1={Y(s.low)} y2={Y(s.high)} stroke="#a3a1a6" strokeWidth="3" vectorEffect="non-scaling-stroke" />)}
                <path d={d.seasons.map((s, i) => `${i ? "L" : "M"}${X(i)} ${Y(s.gap)}`).join("")} fill="none" stroke="#ff3b2e" strokeWidth="3" vectorEffect="non-scaling-stroke" />
              </svg>
              {d.seasons.map((s, i) => s.said !== null && <i key={`said ${s.year}`} className="ring" style={{ left: `${(X(i) / W) * 100}%`, top: `${(Y(s.said) / H) * 100}%` }} />)}
              {d.seasons.map((s, i) => <i key={s.year} className={s.year === year ? "this-year" : undefined} style={{ left: `${(X(i) / W) * 100}%`, top: `${(Y(s.gap) / H) * 100}%` }} />)}
            </div>
            <ol>{d.seasons.map((s) => <li key={s.year} className={s.year === year ? "this-year" : undefined}><b>{s.year}</b><span className="long">{s.mates.map(last).join(", ")}</span><span className="short">{s.mates.join(" ")}</span><small>{s.gap < 0 ? "−" : "+"}{Math.abs(s.gap).toFixed(2)}<u>%</u></small></li>)}</ol>
          </> : <p className="none">Not enough races with a teammate in any season up to {year}.</p>}
          <p className="cap">Each dot is the middle race of a season, and the grey line its 95% range. {d.seasons.some((s) => s.said !== null) && "A ring is what the seasons before it say, if no driver ever changed. "}Below are the teammates and the gap in percent of the lap time.</p>
        </div>
        <div className="field pad">
          <h3 className="sub">{here ? `${LAPS} laps at this race's pace` : "No comparison in this race"}</h3>
          <p className="cap">{here ? `${last(here.gap < 0 ? code : here.mate)} would be about ${metres} metres ahead of ${last(here.gap < 0 ? here.mate : code)}. ${here.before === null ? "" : `In the races before this one, ${last(code)} was in the middle ${side(here.before)}, and in this one ${side(here.gap)}.`}` : `${last(code)} or the teammate had fewer than ${data.used} usable laps.`}</p>
          <canvas ref={canvas} className="plan" role="img" aria-label={here ? `The circuit with both teammates, ${metres} metres apart` : "The circuit"} />
        </div>
      </div>
    </Feature>
  );
}
