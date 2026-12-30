import { isSlowed } from "../lib/races";
import { useMemo, useState } from "react";
import type { Pressure, PressureKind } from "../lib/data";
import { PRESSURE, pressureSay } from "../lib/drivers";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { signed } from "../lib/say";
import type { Runner } from "../lib/trackview";
import { Helmet, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "Lap times under pressure and in rain", KINDS: PressureKind[] = ["behind", "last", "rain"];
export default function PressureRain({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Pressure>(shown && `races/${shown.race.id}-pressure.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Pressure; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = [...people.keys()].filter((c) => data.drivers[c]);
  const [code, pick] = useDriver(codes, query.get("d")), [kind, choose] = useState<PressureKind>("behind"), [n, look] = useState(0);
  const d = data.drivers[code], who = [code, ...(d.mate && data.drivers[d.mate] ? [d.mate] : [])], k = d.kinds[kind], hot = d.close[Math.min(n, d.close.length - 1)];
  const every = who.flatMap((c) => { const q = data.drivers[c].kinds[kind]; return [q.here ?? 0, q.season?.low ?? 0, q.season?.high ?? 0]; }), most = Math.max(0.2, ...every.map(Math.abs)) * 1.05, X = (v: number) => 50 + (v / most) * 50;
  const cars = useMemo<Runner[]>(() => {
    if (!hot) return [];
    const [a, b] = [people.get(code)!, people.get(hot[1])];
    return [{ code, team: teamOf(year, a.team), second: a.second, ghost: false, from: -0.2, at: 0.012 }, ...(b ? [{ code: b.code, team: teamOf(year, b.team), second: b.second, ghost: false, from: -0.32, at: 0.012 - hot[3] }] : [])];
  }, [hot, code, people, year]);
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, undefined, cars, { key: `${code}${n}` });
  const bar = (v: number | null, range: [number, number] | null, red: boolean) => (
    <span className="axis">{v !== null && <i style={{ left: `${Math.min(50, X(v))}%`, width: `${Math.abs(X(v) - 50)}%`, background: red ? "#ff3b2e" : "#6a6972" }} />}{range && <em style={{ left: `${X(range[0])}%`, width: `${X(range[1]) - X(range[0])}%` }} />}</span>
  );
  return (
    <Feature id="pressure" race={race.id} title={TITLE} say={pressureSay(data, code, kind, year, last, isSlowed(race.id))}
      facts={[{ value: k.here === null ? "–" : `${signed(k.here)} s`, label: `${last(code)} in this race. Plus is time lost` }, { value: k.season ? `${signed(k.season.change)} s` : "–", label: k.season ? `Average of ${k.races} races in ${year}` : `Fewer than ${kind === "rain" ? data.rainy : data.races} races in ${year}` },
        { value: d.close.length, label: `Laps begun with a car less than ${data.close} second behind` }]}
      notes={<details>
        <summary>How it is worked out, and what it does not say</summary>
        <div>
          <p>True race pace first takes tyres, fuel, the track and traffic ahead out of every clean lap. What is left is compared with the same driver's other laps in the race, so a driver is always measured against normal laps of their own. A race needs at least {data.such} such laps.</p>
          <p>For rain, a driver is compared with the teammate on laps that both drove on tyres for the wet, set against their usual gap in dry races of the season. The two are mirror images, so one race says nothing about which of them made the difference.</p>
          <p>These are results, not nerves or talent. A car may be followed closely because it is already slow, and the laps before the flag are often driven to save the car.</p>
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={(c) => { pick(c); look(0); }}>
          <div className="zoom" role="group" aria-label="Kind of laps">{KINDS.map((x) => <button key={x} aria-pressed={x === kind} onClick={() => choose(x)}>{PRESSURE[x].name}</button>)}</div>
        </Pick>
        <div className="diagnose">
          <div className="field">
            <canvas ref={canvas} className="plan" role="img" aria-label={hot ? `The circuit at the start of lap ${hot[0]}: ${last(hot[1])} ${hot[2].toFixed(1)} seconds behind ${last(code)}` : "The circuit"} />
            {hot ? <div className="close-laps"><p className="cap">Lap {hot[0]} began with {last(hot[1])} {hot[2].toFixed(1)} s behind.</p>
              <div className="cta">{d.close.length > 1 && <button className="b dark" onClick={() => look((n + 1) % d.close.length)}>Next such lap</button>}<a className="b dark" href={replayLink(race.id, { lap: hot[0], d: code })}>Watch it</a></div></div>
              : <p className="cap">No clean lap of {last(code)} began with a car this close behind.</p>}
          </div>
          <div className="changes">
            <p className="ends-of"><span>Gained time</span><span>Lost time</span></p>
            {who.map((c) => { const q = data.drivers[c].kinds[kind]; return (
              <div key={c} className={c === code ? "me" : undefined}>
                <h2>{people.get(c) && <Helmet who={people.get(c)!} />}{last(c)}</h2>
                <p><span>This race</span>{bar(q.here, null, c === code)}<b>{q.here === null ? "too few" : signed(q.here)}</b></p>
                <p><span>{year}</span>{bar(q.season?.change ?? null, q.season && [q.season.low, q.season.high], c === code)}<b>{q.season ? signed(q.season.change) : "too few"}</b></p>
              </div>
            ); })}
            <p className="cap">Seconds a lap, {PRESSURE[kind].when}. The thin line is the 95% range over races.{kind !== "rain" && ` The average driver: ${signed(data.field[kind].season)} s in ${year}.`}</p>
          </div>
        </div>
      </div>
    </Feature>
  );
}
