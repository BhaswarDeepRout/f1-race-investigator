import { useState } from "react";
import type { Tyres as File } from "../lib/data";
import { TYRES } from "../lib/format";
import { personOf } from "../lib/grid";
import { keep, recall } from "../lib/settings";
import { list, secs, signed, tyresSay, WEAR_LAPS } from "../lib/say";
import { Helmet, Outline, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { StintBar, tyreColor } from "../ui/stints";
import { useShows } from "../ui/shows";

/** Seconds a lap lost at which a ring is empty: the top of the chart. */
const RING = 3;
const TITLE = "How fast did the tyres wear?";
export default function Tyres({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<File>(shown && `races/${shown.race.id}-tyres.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, people, data }: Shown & { data: File }) {
  const last = (c: string) => personOf(race.year, c).last, all = Object.keys(data.stints).sort((a, b) => data.stints[b].at(-1)!.last - data.stints[a].at(-1)!.last);
  const [me, pick] = useState(() => { const d = recall("driver"); return d && data.stints[d] ? d : all[0]; });
  useShows([me], all);
  const kinds = Object.keys(data.wear ?? {}).filter((k) => data.used![k] >= WEAR_LAPS).sort((a, b) => "SMH".indexOf(a) - "SMH".indexOf(b));
  const mine = (data.laps?.[me] ?? []).filter(([, k]) => kinds.includes(k)), [kind, look] = useState<string | null>(null), shown = kind && kinds.includes(kind) ? [kind] : kinds;
  // The chart: tyre age along, seconds lost upwards.
  const old = Math.max(20, ...Object.values(data.laps ?? {}).flat().filter(([, k]) => kinds.includes(k)).map(([, , a]) => a)), top = 3, low = -1.5, X = (a: number) => 46 + (a / old) * 640, Y = (v: number) => 52 + ((top - Math.min(top, Math.max(low, v))) / (top - low)) * 502;
  return (
    <Feature id="tyres" race={race.id} title={TITLE} say={tyresSay(data, me, last)}
      facts={data.dry ? [
        { value: last(me), label: "The driver beside the field", mark: <Helmet who={people.get(me)!} number /> },
        ...kinds.slice(0, 2).map((k) => ({ value: `${data.wear![k].toFixed(2)} s`, label: `${TYRES[k]} tyres, cost of 10 laps for the field` })),
        { value: `${signed(data.fuel! * 10)} s`, label: "Fuel and track in 10 laps", mark: <span className="mark"><Outline id={race.id} /></span> },
      ] : [
        { value: last(me), label: "The chosen driver", mark: <Helmet who={people.get(me)!} number /> },
        { value: String(data.stints[me].length), label: "Sets of tyres" },
        { value: String(Math.max(...data.stints[me].map((s) => s.last - s.first + 1))), label: "Laps in the longest stint" },
        { value: "Rain", label: "No wear shown", mark: <span className="mark"><Outline id={race.id} /></span> },
      ]}
      notes={<details>
        <summary>How this is worked out</summary>
        <div>
          <p>Fuel gets lighter while tyres get older, so a stint alone cannot show the wear. The effect of fuel and track comes from true race pace: the whole field, on tyres of different age on the same lap. For the comparison with a driver, that driver is left out.</p>
          <p>A dot is one clean lap without the effect of fuel, track and traffic, against new tyres of the same kind at the driver's own pace. The line is the field's wear. Kinds with fewer than {WEAR_LAPS} clean laps in the race are left out{data.dry && Object.keys(data.used!).some((k) => !kinds.includes(k)) ? `, here ${list(Object.keys(data.used!).filter((k) => !kinds.includes(k)).map((k) => `${TYRES[k].toLowerCase()} (${data.used![k]} laps)`))}` : ""}.</p>
          {data.own?.[me] && <table>
            <thead><tr><th scope="col">{last(me)}'s stint</th><th scope="col">Clean laps</th><th scope="col">Against the field, s for 10 laps</th><th scope="col">95% range</th></tr></thead>
            <tbody>{data.own[me].filter((s) => kinds.includes(s.kind)).map((s) => <tr key={s.start}><th scope="row">{TYRES[s.kind]}, from lap {s.start}</th><td>{s.laps}</td><td>{signed(s.more)}</td><td>{signed(s.low)} to {signed(s.high)}</td></tr>)}</tbody>
          </table>}
        </div>
      </details>}>
      <div className="split cars tyres">
        <div className="stage">
          {data.dry ? <>
            <div className="zoom" role="group" aria-label="Kind of tyre">{[null, ...kinds].map((k) => <button key={k ?? "all"} aria-pressed={kind === k} onClick={() => look(k)}>{k ? TYRES[k] : "All tyres"}</button>)}</div>
            <div className="wear" key={`${me}${kind}`}>{shown.map((k) => { const cost = data.wear![k], left = Math.min(1, Math.max(0, 1 - cost / RING)); return <div key={k}>
              <svg viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="25" /><circle cx="32" cy="32" r="25" pathLength="1" strokeDasharray={`${left} 1`} transform="rotate(-90 32 32)" style={{ stroke: tyreColor(k), "--gone": left - 1 } as React.CSSProperties} /><text x="32" y="39" textAnchor="middle">{k}</text></svg>
              <p><b>{cost < 0.005 ? "No loss seen" : `${cost.toFixed(2)} s a lap`}</b><span>lost after 10 laps on {TYRES[k].toLowerCase()} tyres</span></p>
            </div>; })}</div>
            <svg className="graph trace-in" key={`graph${me}${kind}`} viewBox="0 0 700 600" role="img" aria-label={`Seconds lost with tyre age. ${tyresSay(data, me, last)}`}>
              {[-1, 0, 1, 2, 3].map((v) => <g key={v}><line x1="46" x2="690" y1={Y(v)} y2={Y(v)} className={v ? "grid" : "zero"} /><text x="38" y={Y(v) + 5} textAnchor="end">{v > 0 ? `+${v}` : v < 0 ? `−${-v}` : 0}</text></g>)}
              {Array.from({ length: Math.floor(old / 10) + 1 }, (_, i) => <text key={i} x={X(i * 10)} y="576" textAnchor="middle">{i * 10}</text>)}
              <text x="690" y="596" textAnchor="end">Laps on the tyres</text>
              <text x="0" y="24">Seconds lost against new tyres</text>
              {mine.filter(([, k]) => shown.includes(k)).map(([n, k, a, v]) => <circle key={n} cx={X(a)} cy={Y(v)} r="4.5" fill={tyreColor(k)} fillOpacity=".72"><title>{`Lap ${n}, ${TYRES[k].toLowerCase()}, ${a} laps old: ${signed(v)} s`}</title></circle>)}
              {shown.map((k) => { const far = Math.max(...Object.values(data.laps!).flat().filter((x) => x[1] === k).map((x) => x[2])), end = (data.wear![k] * far) / 10; return <g key={k}><line x1={X(0)} y1={Y(0)} x2={X(far)} y2={Y(end)} stroke="#0a0a0b" strokeWidth="7" /><line x1={X(0)} y1={Y(0)} x2={X(far)} y2={Y(end)} stroke={tyreColor(k)} strokeWidth="3" /><text x={Math.min(676, X(far) + 6)} y={Y(end) - 8} className="mark-word" textAnchor="end">{TYRES[k]}</text></g>; })}
            </svg>
            <p className="cap">The more of a ring is gone, the more pace is gone after 10 laps: an empty ring would be {RING} s a lap. Dots are {last(me)}'s clean laps, lines are the field. {secs(data.wear![kinds[0]])} for 10 laps means that each lap costs that much more after 10 laps.</p>
          </> : <p className="none">Rain: the track changes faster than the tyres, so no wear is shown here.</p>}
        </div>
        <ol className="sets" aria-label="Drivers and their tyres">
          {all.map((c) => <li key={c}><button aria-pressed={c === me} onClick={() => { pick(c); keep("driver", c); }}><Helmet who={people.get(c)!} /><b>{c}</b><StintBar stints={data.stints[c]} total={data.total} /></button></li>)}
        </ol>
      </div>
    </Feature>
  );
}
