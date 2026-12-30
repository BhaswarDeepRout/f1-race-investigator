import { useEffect, useState } from "react";
import type { Pace as File, PaceRow } from "../lib/data";
import { lapTime, TYRES } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { keep, recall, useSettings } from "../lib/settings";
import { level, list, ordinal, paceSay, rankBy, signed } from "../lib/say";
import { Helmet, Outline, Plate, useData } from "../ui/bits";
import { slowed } from "../lib/season";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useShows } from "../ui/shows";

const STEPS: { name: string; words: string; of: (d: PaceRow) => number }[] = [
  { name: "Plain average", words: "The average of each driver's clean laps, with nothing taken out.", of: (d) => d.raw },
  { name: "Minus tyres", words: "The effect of the kind and age of the tyres is taken out.", of: (d) => d.raw - d.tyre },
  { name: "Minus fuel", words: "Fuel burnt off and the track changing are taken out too. The two cannot be told apart, so this is an estimate.", of: (d) => d.raw - d.tyre - d.lap },
  { name: "Minus traffic", words: "Laps spent close behind another car are corrected as well. This is true race pace.", of: (d) => d.pace },
];

const TITLE = "Who was really fastest?";
export default function Pace({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<File>(shown && `races/${shown.race.id}-pace.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, people, data }: Shown & { data: File }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, { motion } = useSettings();
  const [step, go] = useState(STEPS.length - 1), [running, run] = useState(false);
  const [picked, pick] = useState(() => { const d = recall("driver"); return data.drivers.some((x) => x.code === d) ? d! : data.drivers[0].code; });
  useShows([picked], data.drivers.map((x) => x.code));
  useEffect(() => {
    if (!running) return;
    if (step >= STEPS.length - 1) return run(false);
    const id = setTimeout(() => go(step + 1), 1500);
    return () => clearTimeout(id);
  }, [running, step]);
  const of = STEPS[step].of, order = rankBy(data, of), best = Math.min(...data.drivers.map(of)), final = step === STEPS.length - 1;
  const most = Math.max(...data.drivers.flatMap((d) => STEPS.map((s) => s.of(d) - Math.min(...data.drivers.map(s.of)))), ...data.drivers.map((d) => d.high - data.drivers[0].pace));
  const me = data.drivers.find((d) => d.code === picked)!, X = (v: number) => Math.max(0, (v / most) * 100), tops = level(data).length;
  const few = Object.entries(data.too_few).filter(([, n]) => n > 0);
  return (
    <Feature id="pace" race={race.id} title={TITLE} say={paceSay(data, last)} warn={slowed(race.id)}
      facts={[
        { value: lapTime(me.pace), label: `${last(picked)}'s true pace, ${ordinal(rankBy(data, (d) => d.pace).get(picked)!)}`, mark: <Helmet who={people.get(picked)!} number /> },
        { value: `${signed(me.tyre)} s`, label: "from tyres" },
        { value: `${signed(me.lap)} s`, label: "from fuel and the track" },
        { value: `${signed(me.traffic)} s`, label: "from traffic", mark: <span className="mark"><Outline id={race.id} /></span> },
      ]}
      notes={<>
        <details>
          <summary>How this is worked out</summary>
          <div>
            <p>One calculation for the whole race finds what fits all {data.used} clean laps best: how fast each driver was, how the lap times moved as fuel burnt off, how much each kind of tyre cost with age, and what a lap close behind another car cost. {data.clean - data.used} odd laps were left out.</p>
            <p>In this race, starting a lap less than {data.near[0]} second behind another car cost {data.traffic[0].toFixed(2)} s, and up to {data.near[1]} seconds cost {data.traffic[1].toFixed(2)} s. Ten laps of tyre age cost {list(Object.entries(data.wear).map(([t, v]) => `${v.toFixed(2)} s on ${TYRES[t].toLowerCase()} tyres`))}.{Object.values(data.wear).some((v) => v === 0) ? " A cost of 0.00 means that no wear could be told apart from the changing track." : ""}</p>
            <p>A plus means the driver lost more time than the average driver to that effect. The thin line is a 95% range from repeating the calculation on resampled laps.</p>
          </div>
        </details>
        <details>
          <summary>Every driver as a table</summary>
          <div>
            <table>
              <thead><tr><th scope="col">Driver</th><th scope="col">Plain average</th><th scope="col">Tyres</th><th scope="col">Fuel and track</th><th scope="col">Traffic</th><th scope="col">True pace</th><th scope="col">Laps</th></tr></thead>
              <tbody>{data.drivers.map((d) => <tr key={d.code}><th scope="row">{last(d.code)}</th><td>{lapTime(d.raw)}</td><td>{signed(d.tyre)}</td><td>{signed(d.lap)}</td><td>{signed(d.traffic)}</td><td>{lapTime(d.pace)}</td><td>{d.laps}</td></tr>)}</tbody>
            </table>
          </div>
        </details>
      </>}>
      <div className="paces">
        <div className="tools">
          <div className="zoom" role="group" aria-label="What is taken out">
            {STEPS.map((s, i) => <button key={s.name} aria-pressed={i === step} onClick={() => { run(false); go(i); }}>{s.name}</button>)}
          </div>
          {motion && <button className="b" disabled={running} onClick={() => { go(0); run(true); }}>Take them out one by one</button>}
        </div>
        <p className="cap" aria-live="polite">{STEPS[step].words} Bars show seconds a lap behind the fastest.{final && tops > 1 ? ` The first ${tops} are too close to separate.` : ""}</p>
        <ol style={{ "--rows": data.drivers.length } as React.CSSProperties}>
          {data.drivers.map((d) => {
            const v = of(d) - best, base = data.drivers[0].pace;
            return (
              <li key={d.code} style={{ transform: `translateY(${(order.get(d.code)! - 1) * 100}%)` }}>
                <button aria-pressed={d.code === picked} onClick={() => { pick(d.code); keep("driver", d.code); }} aria-label={`${ordinal(order.get(d.code)!)}: ${last(d.code)}, ${v.toFixed(2)} seconds a lap behind the fastest, from ${d.laps} laps`}>
                  <span className="n">{order.get(d.code)}</span><Helmet who={people.get(d.code)!} /><Plate year={year} team={people.get(d.code)!.team} /><span className="nm">{last(d.code)}</span>
                  <span className="axis"><i style={{ transform: `scaleX(${Math.max(0.012, X(v) / 100)})`, background: d.code === picked ? "#fff" : teamOf(year, people.get(d.code)!.team).main }} />{final && <em style={{ left: `${X(d.low - base)}%`, width: `${X(d.high - base) - X(d.low - base)}%` }} />}</span>
                  <b>{v < 0.005 ? lapTime(of(d)) : `+${v.toFixed(2)}`}</b><small>{d.laps} laps</small>
                </button>
              </li>
            );
          })}
        </ol>
        {few.length > 0 && <p className="cap">No result for {list(few.map(([c, n]) => `${last(c)} (${n} clean ${n === 1 ? "lap" : "laps"})`))}: {data.least} are needed.</p>}
      </div>
    </Feature>
  );
}
