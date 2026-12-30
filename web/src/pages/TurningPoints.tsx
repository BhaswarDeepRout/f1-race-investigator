import { useMemo, useState } from "react";
import { factsOf, turningSay } from "../lib/chain";
import type { Turning } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { onBlack } from "../lib/color";
import { replayLink } from "../lib/route";
import type { Runner } from "../lib/trackview";
import { Helmet, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { recall } from "../lib/settings";
import { useShows } from "../ui/shows";

const TITLE = "When did the race tilt?", W = 1000, H = 320;
export default function TurningPoints({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Turning>(shown && `races/${shown.race.id}-turning.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Turning; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = Object.keys(data.chance);
  // The list is made after the race, so it may leave out a swing that was soon undone. One line for each lap: the car whose chance moved most on that lap.
  const turns = useMemo(() => [...new Set(data.turns.map(([n]) => n))].map((lap) => data.points.filter((p) => p.lap === lap && data.turns.some(([n, c]) => n === lap && c === p.code)).sort((a, b) => Math.abs(b.after - b.before) - Math.abs(a.after - a.before))[0]), [data]);
  const asked = Number(query.get("lap")), [lap, go] = useState(() => (asked >= 1 && asked <= data.total ? asked : ((turns.filter((t) => t.code === recall("driver")).at(-1) ?? turns.at(-1))?.lap ?? Math.ceil(data.total / 2))));
  const X = (n: number) => ((n - 1) / (data.total - 1)) * W, Y = (v: number) => H - 6 - v * (H - 12);
  const now = codes.flatMap((c) => { const v = data.chance[c][lap - 1]; return v === null || v === undefined ? [] : [[c, v] as [string, number]]; }).sort((a, b) => b[1] - a[1]).slice(0, 5), top = now[0][0];
  const at = turns.find((t) => t.lap === lap)?.code;
  useShows([at ?? (turns.length ? null : top)], turns.length ? turns.map((t) => t.code) : [top]);
  const color = (c: string) => { const p = people.get(c); return p ? onBlack(teamOf(year, p.team).main) : "#a3a1a6"; };
  const cars = useMemo<Runner[]>(() => data.order[lap - 1].slice(0, 4).flatMap((c, i) => { const p = people.get(c), gap = data.gaps[lap - 1][i] / data.lap_times[lap - 1]; return p && gap < 0.95 ? [{ code: c, team: teamOf(year, p.team), second: p.second, ghost: false, from: 0.6 - gap, at: 0.99 - gap }] : []; }), [data, lap, people, year]);
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, [58, 34], cars, { key: race.id });
  const slow = useMemo(() => [...data.states].flatMap((s, i) => (s === "g" || s === "y" ? [] : [i + 1])), [data]);
  return (
    <Feature id="turning" race={race.id} title={TITLE} say={turningSay(data, lap, last)}
      facts={[{ value: `${Math.round(now[0][1] * 100)}%`, label: `${last(top)}, the favourite after lap ${lap}` }, { value: turns.length, label: `${turns.length === 1 ? "Lap" : "Laps"} on which a chance moved by ${Math.round(data.swing * 100)} points and stayed there` }, { value: last(data.winner), label: "First on the road at the flag" }]}
      notes={<details>
        <summary>How the chances are worked out</summary>
        <div>
          <p>When a lap ends, a regression shares 100% between the cars that are still running. It reads the gaps, the places, each car's pace so far, whether a stop is still owed under the tyre rules, the laps to go, and the flag on that lap. It learned from {data.learned[0]} to {data.learned[1]}. A stop, a safety car or rain that is still to come is not known to it.</p>
          <p>Chances between 40% and 80% were too low in the check: such a favourite won more often than was said. A correction learned from earlier seasons did not help on later ones, so the chances are shown as they are. Read them as "ahead, and probably safer than it says", not as exact numbers.</p>
          <p>A turning point is a move of at least {Math.round(data.swing * 100)} points on one lap that is not at least half undone within {data.back} laps. A car that goes into the pits often loses its chance on that lap and gets it back on the next one. This list is made after the race, so it knows those {data.back} laps. The chances and facts shown for each lap know nothing that came later. {data.undone.length ? `${data.undone.length} ${data.undone.length === 1 ? "move was" : "moves were"} left out here, counting each car and the way back.` : "No move was left out here."}</p>
          <p>A turning point says when a chance moved, and what the timing data shows on that lap. It does not say who or what caused it. Time penalties after the flag are not included.</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="pad">
          <div className="plot tilt trace-in">
            <span className="up">100%</span><span className="down">0%</span>
            <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`Chance to win, lap by lap. After lap ${lap}: ${now.map(([c, v]) => `${last(c)} ${Math.round(v * 100)}%`).join(", ")}`}>
              {slow.map((l) => <rect key={l} x={X(l) - W / data.total / 2} width={W / data.total} y={0} height={H} fill="#3a3006" />)}
              {turns.map((t) => <line key={t.lap} x1={X(t.lap)} x2={X(t.lap)} y1={0} y2={H} stroke="#5c0704" strokeWidth="2" vectorEffect="non-scaling-stroke" />)}
              {codes.map((c) => <path key={c} d={data.chance[c].map((v, i) => (v === null ? "" : `${i && data.chance[c][i - 1] !== null ? "L" : "M"}${X(i + 1).toFixed(1)} ${Y(v).toFixed(1)}`)).join("")} fill="none" stroke={color(c)} strokeWidth={now.some(([d]) => d === c) ? 3 : 1.3} strokeDasharray={people.get(c)?.second ? "9 5" : undefined} vectorEffect="non-scaling-stroke" />)}
              <line x1={X(lap)} x2={X(lap)} y1={0} y2={H} stroke="#fff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
            </svg>
          </div>
          <label className="gapline lap-slider"><span className="hide">Lap</span><input type="range" min={1} max={data.total} value={lap} onChange={(e) => go(Number(e.target.value))} aria-valuetext={`Lap ${lap}`} /></label>
          <p className="cap">Chance to win after each lap. A dashed line is a team's second car. Dark red lines are turning points{slow.length ? ", and yellow is a safety car, a virtual one or a red flag" : ""}. Now: lap {lap} of {data.total}.</p>
        </div>
        <div className="diagnose">
          <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={`The first cars on the circuit when the leader ended lap ${lap}`} /><p className="cap">The first cars as lap {lap} ended.</p></div>
          <div className="moves-list">
            <h2 className="sub">After lap {lap}</h2>
            <ol className="win">{now.map(([c, v]) => <li key={c}>{people.get(c) ? <Helmet who={people.get(c)!} /> : <span />}<b>{last(c)}</b><i><em style={{ width: `${v * 100}%`, background: color(c) }} /></i><b>{v < 0.01 ? "<1%" : `${Math.round(v * 100)}%`}</b></li>)}</ol>
            <div className="cta"><a className="b dark" href={replayLink(race.id, { lap, d: top })}>Watch the lap</a></div>
          </div>
        </div>
        <h2 className="sub pad">{turns.length ? "Turning points" : "No turning point"}</h2>
        <p className="cap pad">Made after the race: moves that were mostly undone within {data.back} laps, such as around a pit stop, are left out{data.undone.length ? `, ${data.undone.length} here` : ""}.</p>
        {turns.length ? <ol className="turns-list">{turns.map((t) => <li key={t.lap}><button aria-pressed={t.lap === lap} onClick={() => go(t.lap)}><span className="n">{t.lap}</span><span><b>{last(t.code)}: {Math.round(t.before * 100)}% to {Math.round(t.after * 100)}%</b><small>{factsOf(t, last)}</small></span></button></li>)}</ol>
          : <p className="cap pad">No car's chance moved by {Math.round(data.swing * 100)} points on one lap and stayed there.</p>}
      </div>
    </Feature>
  );
}
