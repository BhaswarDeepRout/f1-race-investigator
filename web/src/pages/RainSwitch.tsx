import { useMemo, useState } from "react";
import type { Circuit } from "../lib/data";
import type { Team } from "../lib/grid";
import { changeOfTyres, switchSay, TYRE, type Change, type Rain, type Wet } from "../lib/round";
import type { Runner } from "../lib/trackview";
import { RACES, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { tyreColor } from "../ui/stints";
import { useTrack } from "../ui/useTrack";

const TITLE = "When was it time to change tyres?";
export default function RainSwitch({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Rain>(shown && "rain.json");
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}
const color = (k: string) => tyreColor(k === "S" ? "M" : k), nameOf = (r: Wet) => `${r.name.replace(" Grand Prix", "")} ${r.year}`, key = (r: Wet) => `${r.year} ${r.event}`;
/** Our own plain cars: one for each kind of tyre, in the colour of its tyre. */
const paint = (k: string): Team => ({ code: k, main: color(k), dark: "#1b1b1f", accent: "#f7f5f4" });

function Page({ race, circuit, data }: Shown & { data: Rain }) {
  const app = data.app[race.id], [chosen, choose] = useState<string | null>(null), r = data.races.find((x) => key(x) === chosen) ?? app, own = r === app, here = RACES.find(([id]) => id === race.id)![1];
  const there = useData<Circuit>(!own && r.circuit ? `circuits/${r.circuit}.json` : null), map = own ? circuit : there, best = Math.max(0, r.changes.findIndex((c) => c.point !== null)), [picked, pick] = useState<number | null>(null), c = r.changes[picked ?? best] as Change | undefined;
  const found = data.races.filter((x) => x.changes.some((q) => q.point !== null)), rest = data.races.filter((x) => !found.includes(x) && x.changes.length), go = (k: string | null) => { choose(k); pick(null); }, seen = data.races.length;
  return (
    <Feature id="rain-switch" race={race.id} title={TITLE} say={own ? switchSay(app) : `${nameOf(r)}: ${c ? changeOfTyres(c) : switchSay(r)}`}
      facts={[{ value: c?.point ?? "–", label: c?.point ? `Lap from which the ${TYRE[c.new]} tyre was quicker, seen afterwards` : `No switch point in ${own ? here : nameOf(r)}` }, { value: c?.known ?? "–", label: c?.known ? "Lap after which the laps driven so far showed it" : "No lap on which it was known" },
        { value: c?.at ?? "–", label: c ? `Most cars on ${TYRE[c.new]} tyres from this lap` : "Most cars never changed the kind of tyre" }, { value: `${found.length} of ${seen}`, label: "Wet races of 2018 to 2025 with a switch point" }]}
      notes={<details>
        <summary>Two questions, and what is left out</summary>
        <div>
          <p><b>When was the other tyre quicker?</b> That is seen afterwards, with all laps of up to {data.around} laps on either side of the lap on which most cars had changed. <b>What could be known on the lap?</b> For that, only the laps driven until then are used. It is the first lap after which they make it at least {Math.round(100 * data.sure)}% sure that the new tyre is quicker.</p>
          <p>Only laps on a clear road count: no flags, no safety car, no laps into or out of the pits, and at least two seconds to the car ahead. A slow driver on the better tyre would look like a slow tyre. So each driver's own pace is taken out, as far as their laps show it.</p>
          <p>A switch point needs at least {data.least[0]} laps by {data.least[1]} cars on each kind of tyre, and {data.least[2]} laps with both together. If its 95% range is wider than six laps, or runs past the laps on which both tyres were seen, the page gives no lap.</p>
          <p>It does not say what a team should have done. A stop also costs time and places, and nobody knew when the rain would stop.</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="who"><div className="zoom left" role="group" aria-label="Race"><button aria-pressed={own} onClick={() => go(null)}>{here}</button>{found.map((x) => <button key={key(x)} aria-pressed={x === r} onClick={() => go(key(x))}>{nameOf(x)}</button>)}</div>
          <label className="versus"><span>Without one</span><select value={rest.some((x) => key(x) === chosen) ? chosen! : ""} onChange={(e) => go(e.target.value || null)}><option value="">Choose</option>{rest.map((x) => <option key={key(x)} value={key(x)}>{nameOf(x)}</option>)}</select></label></div>
        {r.changes.length > 1 && <div className="who"><div className="zoom left" role="group" aria-label="Change of tyres">{r.changes.map((q, i) => <button key={q.at} aria-pressed={q === c} onClick={() => pick(i)}>Lap {q.at}: {TYRE[q.old]} to {TYRE[q.new]}</button>)}</div></div>}
        {c?.lines?.length ? <Cross key={`${key(r)}${c.at}`} c={c} map={map} /> : <div className="diagnose">
          <div className="field">{map ? <Still map={map} /> : <p className="none">No outline of this circuit in our data.</p>}</div>
          <div className="causes"><h3 className="sub">Laps on each kind of tyre</h3>
            <ol>{Object.entries(r.kinds).sort((a, b) => b[1].laps - a[1].laps).map(([k, v]) => <li key={k}><span>{TYRE[k][0].toUpperCase() + TYRE[k].slice(1)}, {v.cars} cars</span><i><em style={{ width: `${(v.laps / Math.max(...Object.values(r.kinds).map((x) => x.laps))) * 100}%`, background: color(k) }} /></i><b>{v.laps.toLocaleString("en")}</b></li>)}</ol>
            <p className="cap">{own ? `This page has nothing to compare for ${here}. ${found.length} other wet races have a switch point: choose one above.` : "Too few laps on both kinds of tyre at the same time to draw two lines."}</p></div>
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
/** Two tyre lines that cross, and the same gap as two cars on the real circuit. */
function Cross({ c, map }: { c: Change; map: Circuit | null }) {
  const lines = c.lines!, first = lines[0].lap, end = lines[lines.length - 1].lap, all = lines.flatMap((l) => [l.old, l.new]).filter((v): v is number => v !== null), low = Math.min(...all), high = Math.max(...all), [lap, go] = useState(Math.min(end, Math.max(first, c.point ?? c.at))), at = lines.find((l) => l.lap === lap) ?? lines[0];
  const X = (n: number) => 40 + ((n - first) / Math.max(1, end - first)) * (W - 80), Y = (s: number) => 34 + ((s - low) / Math.max(1, high - low)) * (H - 80), drawn = (k: "old" | "new") => { let on = false; return lines.map((l) => { const v = l[k]; if (v === null) return ""; const d = `${on ? "L" : "M"}${X(l.lap).toFixed(1)} ${Y(v).toFixed(1)}`; on = true; return d; }).join(""); };
  const g = at.gap[0], quick = g < 0 ? c.new : c.old, slow = g < 0 ? c.old : c.new, sure = at.gap[1] * at.gap[2] > 0;
  return (
    <div className="diagnose">
      <div className="pad-top">
        <h3 className="sub">Lap time on each tyre</h3>
        <div className="plot year cross">
          <span className="up">Quicker</span><span className="down">Slower</span>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={changeOfTyres(c)}>
            {c.point !== null && <rect className="lit" x={X(c.low!) - 14} width={X(c.high!) - X(c.low!) + 28} y="0" height={H} fill="#5c0704" />}
            {c.known !== null && <line x1={X(c.known)} x2={X(c.known)} y1="0" y2={H} stroke="#f7f5f4" strokeWidth="2" strokeDasharray="4 5" vectorEffect="non-scaling-stroke" />}
            <line x1={X(lap)} x2={X(lap)} y1="0" y2={H} stroke="#e10600" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
          <div className="drawn"><svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" aria-hidden="true">{(["old", "new"] as const).map((k) => <path key={k} d={drawn(k)} fill="none" stroke={color(c[k])} strokeWidth="4" vectorEffect="non-scaling-stroke" />)}</svg>
            {c.dots?.filter(([n, , s]) => n >= first && n <= end && s >= low - 1 && s <= high + 1).map(([n, isNew, s, who], i) => <i key={i} title={`${who}, lap ${n}`} style={{ left: `${X(n) / 10}%`, top: `${(Y(s) / H) * 100}%`, background: color(isNew ? c.new : c.old) }} />)}</div>
        </div>
        <label className="gapline lap-slider"><input type="range" min={first} max={end} value={lap} onChange={(e) => go(Number(e.target.value))} aria-label="Lap" aria-valuetext={`Lap ${lap}`} /></label>
        <p className="cap keyed"><i style={{ background: color(c.old) }} />{TYRE[c.old]} <i style={{ background: color(c.new) }} />{TYRE[c.new]}. Laps {first} to {end}. Each dot is one lap, with the driver's own pace taken out.{c.point !== null ? " The red band is the switch point with its range." : ""}{c.known !== null ? " The dashed line is the lap after which it was known." : ""}</p>
      </div>
      <div className="field">
        <p className="picked" aria-live="polite">Lap {lap}: the {TYRE[quick]} tyre is {Math.abs(g).toFixed(1)} s quicker{sure ? "" : ", but that could be chance"}.</p>
        {map ? <Two map={map} quick={quick} slow={slow} gap={Math.abs(g)} time={Math.min(at.old ?? high, at.new ?? high)} /> : <p className="none">No outline of this circuit in our data.</p>}
      </div>
    </div>
  );
}
function Two({ map, quick, slow, gap, time }: { map: Circuit; quick: string; slow: string; gap: number; time: number }) {
  const behind = Math.min(0.9, gap / time), cars = useMemo<Runner[]>(() => [[quick, 0.96], [slow, 0.96 - behind]].map(([k, at]) => ({ code: TYRE[k as string].toUpperCase(), team: paint(k as string), second: false, ghost: false, at: at as number })), [quick, slow, behind]);
  const pieces = useMemo(() => [{ from: 0.96 - behind, to: 0.96, color: "#ff3b2e", wide: 9 }], [behind]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(map, pieces, none, [58, 34], cars);
  return <><canvas ref={canvas} className="plan" role="img" aria-label={`The circuit: the ${TYRE[slow]} tyre is ${gap.toFixed(1)} seconds behind after one lap`} /><p className="cap">The gap after this one lap, on this race's circuit. The cars are our own drawings, in the colour of their tyres.</p></>;
}
