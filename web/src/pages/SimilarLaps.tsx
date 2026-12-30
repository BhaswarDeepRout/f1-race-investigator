import { useMemo, useState } from "react";
import type { Alike, Traces } from "../lib/data";
import { alikeSay } from "../lib/drivers";
import { lapTime } from "../lib/format";
import { personOf } from "../lib/grid";
import { secs } from "../lib/say";
import { Helmet, Tyre, useData } from "../ui/bits";
import { Feature, Loading, PaceNote, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { Telemetry } from "../ui/Telemetry";
import { useTrack } from "../ui/useTrack";
import { speedOf } from "../lib/telemetry";

const TITLE = "Which laps look like this one?", PARTS = 60, APART = 4; // km/h: less than this counts as alike
export default function SimilarLaps({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Alike>(shown && `races/${shown.race.id}-similar.json`), traces = useData<Traces>(shown && `races/${shown.race.id}-traces.json`);
  return shown && data && traces ? <Page key={shown.race.id} {...shown} data={data} traces={traces} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, traces, query }: Shown & { data: Alike; traces: Traces; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = [...people.keys()].filter((c) => data.laps[c]);
  const [code, pick] = useDriver(codes, query.get("d")), laps = Object.keys(data.laps[code]).map(Number).sort((a, b) => a - b);
  const [lap, choose] = useState(() => (laps.includes(Number(query.get("lap"))) ? Number(query.get("lap")) : laps[Math.floor(laps.length / 2)])), [k, look] = useState(0);
  const q = data.laps[code][lap], trace = (c: string, n: number) => traces.laps[c].find((t) => t.lap === n)!, mine = trace(code, lap);
  const [c, n] = q.near[k], other = trace(c, n), most = Math.max(q.usual, ...q.near.map((x) => x[2]));
  const gap = other.time - mine.time, pair = useMemo(() => ({ one: { code, trace: mine }, two: { code: c, trace: other } }), [code, mine, c, other]);
  // Where the two laps go apart: red where the chosen lap is faster, white where the other one is, grey where they are alike.
  const pieces = useMemo(() => {
    const a = speedOf(mine), b = speedOf(other), at = (v: Float32Array, x: number) => v[Math.min(v.length - 1, Math.round(x * (v.length - 1)))];
    return Array.from({ length: PARTS }, (_, i) => {
      let sum = 0;
      for (let j = 0; j < 8; j++) { const x = (i + (j + 0.5) / 8) / PARTS; sum += (at(a, x) - at(b, x)) / 8; }
      return { from: i / PARTS, to: (i + 1) / PARTS, color: Math.abs(sum) < APART ? "#4b4a52" : sum > 0 ? "#ff3b2e" : "#f7f5f4", wide: Math.abs(sum) < APART ? 6 : 11 };
    });
  }, [mine, other]);
  const none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, undefined, undefined, { key: `${code}${lap}${k}`, ms: 1000 });
  return (
    <Feature id="similar" race={race.id} title={TITLE} say={alikeSay(data, code, lap, last)}
      facts={[{ value: `${q.near[0][2].toFixed(1)} km/h`, label: "Typical difference in speed to the closest lap" }, { value: `${q.usual.toFixed(1)} km/h`, label: "To the middle lap of all that were searched" }, { value: q.of, label: "Laps searched, by other teams on the same kind of tyre" }]}
      notes={<details>
        <summary>How two laps are compared</summary>
        <div>
          <p>Speed is compared every 8 metres. From each lap, the middle of what the whole field did within {data.around} laps is taken out first. So two laps are not alike only because the track was wet, the cars were light or everyone was slow. The distance is the typical difference of what is left.</p>
          <p>Only laps by drivers of other teams are searched, both on tyres for the dry or both for the wet. Otherwise the closest lap would mostly be the same car again.</p>
          <p>Two laps with the same distance can still have different reasons behind them. A lap that looks alike does not mean that the drivers drove alike.</p>
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={(x) => { pick(x); const v = Object.keys(data.laps[x]).map(Number); choose(v[Math.floor(v.length / 2)]); look(0); }}>
          <label className="versus"><span>Lap</span><select value={lap} onChange={(e) => { choose(Number(e.target.value)); look(0); }}>{laps.map((x) => <option key={x} value={x}>{x}, {lapTime(trace(code, x).time)}</option>)}</select></label>
        </Pick>
        <div className="diagnose">
        <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={`The circuit. Red where ${last(code)} is at least ${APART} km/h faster, white where ${last(c)} is, grey where the two laps are alike`} />
          <p className="cap">Red: {last(code)} faster. White: {last(c)} faster. Grey: less than {APART} km/h apart.</p></div>
        <ol className="alike">
          {q.near.map(([d, m, far], i) => { const t = trace(d, m); return (
            <li key={`${d}${m}`}><button aria-pressed={i === k} onClick={() => look(i)} aria-label={`${last(d)}, lap ${m}, ${far.toFixed(1)} km/h apart`}>
              <span className="n">{i + 1}</span>{people.get(d) && <Helmet who={people.get(d)!} />}<span className="nm"><b>{last(d)}</b><small>Lap {m}, {lapTime(t.time)}</small></span><Tyre kind={t.tyre} />
              <span className="axis"><i style={{ left: 0, width: `${(far / most) * 100}%` }} /></span><b>{far.toFixed(1)} km/h</b>
            </button></li>
          ); })}
          <li className="usual"><span className="n" /><span /><span className="nm"><small>A middling lap, for scale</small></span><span /><span className="axis"><i style={{ left: 0, width: `${(q.usual / most) * 100}%` }} /></span><b>{q.usual.toFixed(1)} km/h</b></li>
        </ol>
        </div>
      </div>
      <Telemetry key={`${code}${lap}${c}${n}`} year={year} circuit={circuit} traces={traces} people={people} {...pair}
        title={`Lap ${lap} beside lap ${n} by ${last(c)}`} lead={`${last(code)} took ${lapTime(mine.time)} and ${last(c)} ${lapTime(other.time)}, ${secs(gap)} ${gap > 0 ? "more" : "less"}. The chart shows the real speeds, with nothing taken out.`}>
        <PaceNote race={race.id} year={year} a={code} b={c} gap={gap} />
      </Telemetry>
    </Feature>
  );
}
