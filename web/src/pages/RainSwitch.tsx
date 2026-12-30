import { useMemo, useState } from "react";
import type { Circuit } from "../lib/data";
import type { Team } from "../lib/grid";
import { changeOfTyres, gaps, switchSay, TYRE, type Change, type Rain, type Wet } from "../lib/round";
import type { Runner } from "../lib/trackview";
import { nameOfRace } from "../lib/races";
import { useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { tyreColor } from "../ui/stints";
import { useTrack } from "../ui/useTrack";

const TITLE = "When did the field change tyres?";
export default function RainSwitch({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Rain>(shown && "rain.json");
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}
const color = (k: string) => tyreColor(k === "S" ? "M" : k), nameOf = (r: Wet) => `${r.name.replace(" Grand Prix", "")} ${r.year}`, key = (r: Wet) => `${r.year} ${r.event}`;
/** Our own plain cars: one for each kind of tyre, in the colour of its tyre. */
const paint = (k: string): Team => ({ code: k, main: color(k), dark: "#1b1b1f", accent: "#f7f5f4" });

function Page({ race, circuit, data }: Shown & { data: Rain }) {
  const app = data.app[race.id], [chosen, choose] = useState<string | null>(null), r = data.races.find((x) => key(x) === chosen) ?? app, own = r === app, here = nameOfRace(race.id)!;
  const there = useData<Circuit>(!own && r.circuit ? `circuits/${r.circuit}.json` : null), map = own ? circuit : there, best = Math.max(0, r.changes.findIndex((c) => c.laps.ok)), [picked, pick] = useState<number | null>(null), c = r.changes[picked ?? best] as Change | undefined;
  const both = c ? gaps(c) : [], found = data.races.filter((x) => x.changes.some((q) => q.laps.ok)), rest = data.races.filter((x) => !found.includes(x) && x.changes.length), go = (k: string | null) => { choose(k); pick(null); }, seen = data.races.length;
  return (
    <Feature id="rain-switch" race={race.id} title={TITLE} say={own ? switchSay(app) : `${nameOf(r)}: ${c ? changeOfTyres(c) : switchSay(r)}`}
      facts={[{ value: c?.at ?? "–", label: c ? `Most cars on ${TYRE[c.new]} tyres from this lap` : "Most cars never changed the kind of tyre" }, { value: both.length || "–", label: "Laps on which both tyres can be compared" },
        { value: both.length ? both.filter((x) => x.gap < 0).length : "–", label: both.length ? `Of them, laps on which the ${TYRE[c!.new]} tyre was quicker` : `Nothing to compare in ${own ? here : nameOf(r)}` }, { value: `${found.length} of ${seen}`, label: "Wet races of 2018 to 2025 with enough laps on both tyres" }]}
      notes={<details>
        <summary>What is shown, why no best lap is named, and what is left out</summary>
        <div>
          <p>The page used to name a lap from which the other tyre was quicker, from a calculation of its own. Tested on pairs of cars that it had not seen, that calculation could not be shown to beat a much simpler sign: the tyre that most cars are on. So the page shows that lap, and names no other.</p>
          <p>The lines join the middle lap time on each tyre, lap by lap, for up to {data.around} laps on either side. Nothing is worked out or smoothed. A tyre can look quick because quick cars were on it.</p>
          <p>Only laps with little in the way count: no flags, no safety car, no laps into or out of the pits, and at least {data.clear === 1 ? "one second" : `${data.clear} seconds`} to the car ahead. Two lines are drawn when there are at least {data.least[0]} such laps by {data.least[1]} cars on each kind of tyre, and {data.least[2]} laps with both together.</p>
          <p>It does not say what a team should have done. A stop also costs time and places, and nobody knew when the rain would stop.</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="who"><div className="zoom left" role="group" aria-label="Race"><button aria-pressed={own} onClick={() => go(null)}>{here}</button>{found.map((x) => <button key={key(x)} aria-pressed={x === r} onClick={() => go(key(x))}>{nameOf(x)}</button>)}</div>
          <label className="versus"><span>Too few laps</span><select value={rest.some((x) => key(x) === chosen) ? chosen! : ""} onChange={(e) => go(e.target.value || null)}><option value="">Choose</option>{rest.map((x) => <option key={key(x)} value={key(x)}>{nameOf(x)}</option>)}</select></label></div>
        {r.changes.length > 1 && <div className="who"><div className="zoom left" role="group" aria-label="Change of tyres">{r.changes.map((q, i) => <button key={q.at} aria-pressed={q === c} onClick={() => pick(i)}>Lap {q.at}: {TYRE[q.old]} to {TYRE[q.new]}</button>)}</div></div>}
        {c?.lines?.length ? <Cross key={`${key(r)}${c.at}`} c={c} map={map} /> : <div className="diagnose">
          <div className="field">{map ? <Still map={map} /> : <p className="none">No outline of this circuit in our data.</p>}</div>
          <div className="causes"><h2 className="sub">Laps on each kind of tyre</h2>
            <ol>{Object.entries(r.kinds).sort((a, b) => b[1].laps - a[1].laps).map(([k, v]) => <li key={k}><span>{TYRE[k][0].toUpperCase() + TYRE[k].slice(1)}, {v.cars} cars</span><i><em style={{ width: `${(v.laps / Math.max(...Object.values(r.kinds).map((x) => x.laps))) * 100}%`, background: color(k) }} /></i><b>{v.laps.toLocaleString("en")}</b></li>)}</ol>
            <p className="cap">{own ? `This page has nothing to compare for ${here}. ${found.length} other wet races have enough laps on two tyres: choose one above.` : "Too few laps on both kinds of tyre at the same time to compare them."}</p></div>
        </div>}
      </div>
    </Feature>
  );
}
function Still({ map }: { map: Circuit }) {
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(map, nothing, none, [34, 34]);
  return <canvas ref={canvas} className="plan" role="img" aria-label="The circuit" />;
}

const W = 1000, H = 330;
/** The lap times on two tyres, and the gap between them as two cars on the real circuit. */
function Cross({ c, map }: { c: Change; map: Circuit | null }) {
  const lines = c.lines!, first = lines[0].lap, end = lines[lines.length - 1].lap, all = lines.flatMap((l) => [l.old, l.new]).filter((v): v is number => v !== null), low = Math.min(...all), high = Math.max(...all), [lap, go] = useState(Math.min(end, Math.max(first, c.at))), at = lines.find((l) => l.lap === lap) ?? lines[0];
  const X = (n: number) => 40 + ((n - first) / Math.max(1, end - first)) * (W - 80), Y = (s: number) => 34 + ((s - low) / Math.max(1, high - low)) * (H - 80), drawn = (k: "old" | "new") => { let on = false; return lines.map((l) => { const v = l[k]; if (v === null) return ""; const d = `${on ? "L" : "M"}${X(l.lap).toFixed(1)} ${Y(v).toFixed(1)}`; on = true; return d; }).join(""); };
  const g = at.old === null || at.new === null ? null : at.new - at.old, quick = g !== null && g < 0 ? c.new : c.old, slow = quick === c.new ? c.old : c.new;
  return (
    <div className="diagnose">
      <div className="pad-top">
        <h2 className="sub">Lap time on each tyre</h2>
        <div className="plot year cross">
          <span className="up">Quicker</span><span className="down">Slower</span>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={changeOfTyres(c)}>
            <line x1={X(c.at)} x2={X(c.at)} y1="0" y2={H} stroke="#f7f5f4" strokeWidth="2" strokeDasharray="4 5" vectorEffect="non-scaling-stroke" />
            <line x1={X(lap)} x2={X(lap)} y1="0" y2={H} stroke="#e10600" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
          <div className="drawn"><svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">{(["old", "new"] as const).map((k) => <path key={k} d={drawn(k)} fill="none" stroke={color(c[k])} strokeWidth="4" vectorEffect="non-scaling-stroke" />)}</svg>
            {c.dots?.filter(([n, , s]) => n >= first && n <= end && s >= low - 1 && s <= high + 1).map(([n, isNew, s, who], i) => <i key={i} title={`${who}, lap ${n}`} style={{ left: `${X(n) / 10}%`, top: `${(Y(s) / H) * 100}%`, background: color(isNew ? c.new : c.old) }} />)}</div>
        </div>
        <label className="gapline lap-slider"><input type="range" min={first} max={end} value={lap} onChange={(e) => go(Number(e.target.value))} aria-label="Lap" aria-valuetext={`Lap ${lap}`} /></label>
        <p className="cap keyed"><i style={{ background: color(c.old) }} />{TYRE[c.old]} <i style={{ background: color(c.new) }} />{TYRE[c.new]}. Laps {first} to {end}. Each dot is one lap by one car, and the lines join the middle ones. From the dashed line on, most cars were on {TYRE[c.new]} tyres.</p>
      </div>
      <div className="field">
        <p className="picked" aria-live="polite">{g === null ? `Lap ${lap}: ${at.old === null && at.new === null ? "no lap that counts" : `only ${TYRE[at.old === null ? c.new : c.old]} tyres on a clear road`}.` : `Lap ${lap}: the middle ${TYRE[quick]} lap was ${Math.abs(g).toFixed(1)} s quicker.`}</p>
        {map ? g === null ? <Still map={map} /> : <Two map={map} quick={quick} slow={slow} gap={Math.abs(g)} time={Math.min(at.old!, at.new!)} /> : <p className="none">No outline of this circuit in our data.</p>}
      </div>
    </div>
  );
}
function Two({ map, quick, slow, gap, time }: { map: Circuit; quick: string; slow: string; gap: number; time: number }) {
  const behind = Math.min(0.9, gap / time), cars = useMemo<Runner[]>(() => [[quick, 0.96], [slow, 0.96 - behind]].map(([k, at]) => ({ code: TYRE[k as string].toUpperCase(), team: paint(k as string), second: false, ghost: false, from: 0, at: at as number })), [quick, slow, behind]);
  const pieces = useMemo(() => [{ from: 0.96 - behind, to: 0.96, color: "#ff3b2e", wide: 9 }], [behind]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(map, pieces, none, [58, 34], cars, { key: `${quick}${gap}`, ms: 1200 });
  return <><canvas ref={canvas} className="plan" role="img" aria-label={`The circuit: the ${TYRE[slow]} tyre is ${gap.toFixed(1)} seconds behind after one lap`} /><p className="cap">The gap after this one lap, on this race's circuit. The cars are our own drawings, in the colour of their tyres.</p></>;
}
