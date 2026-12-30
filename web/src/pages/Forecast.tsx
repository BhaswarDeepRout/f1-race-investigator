import { useEffect, useState } from "react";
import type { Forecast as File } from "../lib/data";
import { lapTime, TYRES } from "../lib/format";
import { personOf } from "../lib/grid";
import simulated from "../lib/simulated.json";
import more from "../lib/simulated-more.json";
import { keep, recall, useSettings } from "../lib/settings";
import { forecastSay, secs, signed } from "../lib/say";
import { Helmet, Outline, useData } from "../ui/bits";
import { Nothing } from "../ui/Nothing";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useShows } from "../ui/shows";

const TITLE = "What will the next laps cost?";
export default function Forecast({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<File>(shown && `races/${shown.race.id}-forecast.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data }: Shown & { data: File }) {
  const last = (c: string) => personOf(race.year, c).last;
  if (!data.dry) return <Nothing id="forecast" title={TITLE} race={race} circuit={circuit} say={forecastSay(data, "", 0, last)} word="No forecast in the rain." />;
  return <Dry race={race} people={people} data={data} last={last} />;
}

function Dry({ race, people, data, last }: Pick<Shown, "race" | "people"> & { data: File; last: (c: string) => string }) {
  const held = (simulated.forecast as Record<string, { within_range: number }>)[race.id]?.within_range ?? (more as Record<string, { within_range: number | null }>)[race.id]?.within_range ?? 1, { motion } = useSettings(), all = Object.keys(data.made!).sort((a, b) => last(a).localeCompare(last(b)));
  const [me, pick] = useState(() => { const d = recall("driver"); return d && data.made![d] ? d : all[0]; });
  useShows([me], all);
  const laps = Object.keys(data.made![me]).map(Number), [want, go] = useState(20), lap = laps.reduce((b, n) => (Math.abs(n - want) < Math.abs(b - want) ? n : b), laps[0]);
  const [told, tell] = useState(false), [running, run] = useState(false);
  useEffect(() => {
    if (!running) return;
    const next = laps.find((n) => n > lap);
    if (!next) return run(false);
    const id = setTimeout(() => go(next), 350);
    return () => clearTimeout(id);
  }, [running, lap]); // eslint-disable-line react-hooks/exhaustive-deps
  const m = data.made![me][lap], times = Object.entries(data.times![me]).map(([n, t]) => [Number(n), t] as const), range = data.range!, first = Math.max(1, lap - 16), end = lap + data.far;
  const seen = times.filter(([n]) => n >= first && n <= lap), later = times.filter(([n]) => n > lap && n <= end);
  // The height is set by what is known now, so that it does not give the later laps away.
  const low = Math.min(...seen.map(([, t]) => t), m.last + Math.min(...m.change.map((c, i) => c + range[i][0]))) - 0.2, high = Math.max(...seen.map(([, t]) => t), m.last + Math.max(...m.change.map((c, i) => c + range[i][1]))) + 0.2;
  const X = (n: number) => 64 + ((n - first) / (end - first)) * 1100, Y = (t: number) => 20 + ((high - Math.min(high, Math.max(low, t))) / (high - low)) * 330, every = high - low > 3 ? 1 : 0.5;
  const fan = [[lap, m.last] as const, ...m.change.map((c, i) => [lap + i + 1, m.last + c + range[i][1]] as const)], back = m.change.map((c, i) => [lap + i + 1, m.last + c + range[i][0]] as const).reverse(), path = (p: (readonly [number, number])[]) => p.map(([n, t]) => `${X(n).toFixed(1)},${Y(t).toFixed(1)}`).join(" ");
  const d10 = m.change[data.far - 1], fuel = data.fuel! * data.far, hit = later.filter(([n, t]) => { const i = n - lap - 1; return t >= m.last + m.change[i] + range[i][0] && t <= m.last + m.change[i] + range[i][1]; }).length;
  return (
    <Feature id="forecast" race={race.id} title={TITLE} say={forecastSay(data, me, lap, last)}
      facts={[
        { value: `${signed(d10)} s`, label: `In ${data.far} laps, against now`, mark: <Helmet who={people.get(me)!} number /> },
        { value: `${signed(d10 - fuel)} s`, label: "From all the rest, the tyres above all" },
        { value: `${signed(fuel)} s`, label: "From lighter fuel, usual here" },
        { value: `${m.age} laps`, label: `On ${TYRES[m.kind].toLowerCase()} tyres`, mark: <span className="mark"><Outline id={race.id} /></span> },
      ]}
      notes={<details>
        <summary>How this is worked out</summary>
        <div>
          <p>A model learned from the races of 2022 to the season before this one how lap times moved over the next {data.far} laps. It sees the last laps of the stint, what the other cars gained or lost lately, the car ahead, and the usual effect of fuel and track at this circuit in earlier seasons. It sees nothing from later laps.</p>
          <p>It does not use the kind of tyre or its age. An earlier version did, and on unseen races it was not clearly better. So the wear shows only through the laps that were already driven.</p>
          <p>The dashed line is the straight trend of the stint so far, the simple method it has to beat. The band should hold 8 of 10 real laps. Laps with a pit stop or a flag are left out.</p>
        </div>
      </details>}>
      <div className="chase forecast">
        {held < 0.7 && <p className="warn" role="note">In this race the band held only {Math.round(held * 100)}% of the real laps, not 80%. Do not rely on it here.</p>}
        <div className="who">
          <label className="versus">Driver<select value={me} onChange={(e) => { pick(e.target.value); keep("driver", e.target.value); }}>{all.map((c) => <option key={c} value={c}>{last(c)}</option>)}</select></label>
          <p className="cap" aria-live="polite">{told ? (later.length ? `${hit} of the next ${later.length} clean laps were inside the band.` : "No clean lap followed.") : "The band shows where 8 of 10 laps should fall."}</p>
          <button className="b dark" onClick={() => tell(!told)}>{told ? "Hide what happened" : "Show what happened"}</button>
        </div>
        <svg className="graph wide" viewBox="0 0 1180 400" preserveAspectRatio="none" role="img" aria-label={forecastSay(data, me, lap, last)}>
          {Array.from({ length: Math.floor((high - low) / every) + 1 }, (_, i) => Math.ceil(low / every) * every + i * every).filter((v) => v < high).map((v) => <line key={v} x1="64" x2="1164" y1={Y(v)} y2={Y(v)} className="grid" />)}
          <g className="fan" key={`${me}${running ? "" : lap}`}><polygon points={path([...fan, ...back])} fill="#e10600" fillOpacity=".34" />
          <line x1={X(lap + 1)} y1={Y(m.last + m.line[0])} x2={X(end)} y2={Y(m.last + m.line[1])} stroke="#a3a1a6" strokeWidth="2" strokeDasharray="7 7" vectorEffect="non-scaling-stroke" />
          <polyline points={path([[lap, m.last], ...m.change.map((c, i) => [lap + i + 1, m.last + c] as const)])} fill="none" stroke="#fff" strokeWidth="3" vectorEffect="non-scaling-stroke" /></g>
          <line x1={X(lap)} x2={X(lap)} y1="10" y2="360" stroke="#fff" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
        </svg>
        <div className="over-graph" aria-hidden="true">
          {seen.map(([n, t]) => <i key={n} className="dot" style={{ left: `${(X(n) / 1180) * 100}%`, top: `${(Y(t) / 400) * 100}%` }} />)}
          {told && later.map(([n, t]) => <i key={n} className="dot later" style={{ left: `${(X(n) / 1180) * 100}%`, top: `${(Y(t) / 400) * 100}%` }} />)}
          {Array.from({ length: Math.floor((high - low) / every) + 1 }, (_, i) => Math.ceil(low / every) * every + i * every).filter((v) => v < high).map((v) => <span key={v} style={{ left: 0, top: `${(Y(v) / 400) * 100}%` }}>{lapTime(v).slice(0, -2)}</span>)}
          {[first, lap, end].map((n) => <span key={n} className="x" style={{ left: `${(X(n) / 1180) * 100}%`, top: "93%" }}>Lap {n}</span>)}
        </div>
        <div className="bar">
          {motion && <button className="b" onClick={() => { if (!running && lap === laps[laps.length - 1]) go(laps[0]); run(!running); }}>{running ? "Pause" : "Lap by lap"}</button>}
          <div className="line">
            <div className="rail"><i className="done" style={{ transform: `scaleX(${(lap - laps[0]) / Math.max(1, laps[laps.length - 1] - laps[0])})` }} /><i className="hand" style={{ left: `${((lap - laps[0]) / Math.max(1, laps[laps.length - 1] - laps[0])) * 100}%` }} /></div>
            <input type="range" min={laps[0]} max={laps[laps.length - 1]} value={lap} aria-label="Lap after which the forecast is made" aria-valuetext={`After lap ${lap}`} onChange={(e) => { run(false); go(Number(e.target.value)); }} />
          </div>
          <b className="after">After lap {lap}</b>
        </div>
        <p className="cap" style={{ paddingBottom: 6 }}>White dots are clean laps, the white line is the forecast{told ? ", and red rings are what then happened" : ""}. The last three laps took {lapTime(m.last)} on average. {Math.abs(d10) < 0.05 ? "" : `Dashed: the straight trend, ${secs(m.line[1])} ${m.line[1] > 0 ? "slower" : "faster"} by then.`}</p>
      </div>
    </Feature>
  );
}
