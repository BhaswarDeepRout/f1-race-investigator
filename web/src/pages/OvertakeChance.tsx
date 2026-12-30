import { useMemo, useState } from "react";
import { duels, overtakeSay } from "../lib/chain";
import type { Duel, Overtake } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { secs } from "../lib/say";
import { recall } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Helmet, Tyre, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

const TITLE = "Will this car get past?", MOST = 20, ROOM: [number, number] = [58, 34], pct = (v: number) => `${Math.round(v * 100)}%`;
export default function OvertakeChance({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Overtake>(shown && `races/${shown.race.id}-overtake.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Overtake; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, runs = useMemo(() => duels(data), [data]);
  const [who, only] = useState<string>(""), top = (r: Duel[]) => Math.max(...r.map((q) => q.chance));
  const list = who ? runs.filter((r) => r[0].back === who || r[0].front === who) : [...runs].sort((a, b) => top(b) - top(a)).slice(0, MOST).sort((a, b) => a[0].lap - b[0].lap);
  // Opens on a duel of the chosen driver, else on the longest one.
  const [run, choose] = useState<Duel[]>(() => { const d = query.get("d") ?? recall("driver"), mine = runs.filter((r) => r[0].back === d || r[0].front === d); return [...(mine.length ? mine : runs)].sort((a, b) => b.length - a.length)[0]; });
  const [k, look] = useState(0), q = run[Math.min(k, run.length - 1)], codes = [...people.keys()].filter((c) => runs.some((r) => r[0].back === c || r[0].front === c));
  useShows([q.back, q.front], codes);
  const take = (r: Duel[]) => { choose(r); look(0); };
  const cars = useMemo<Runner[]>(() => [[q.front, 0.02 + q.gap / 80], [q.back, 0.02]].flatMap(([c, at]) => { const p = people.get(c as string); return p ? [{ code: p.code, team: teamOf(year, p.team), second: p.second, ghost: false, from: (at as number) - 0.25, at: at as number }] : []; }), [q, people, year]);
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, ROOM, cars, { key: `${q.lap}${q.back}${q.front}` });
  const all = data.laps.length, passes = data.laps.filter((l) => l.passed).length, sum = data.laps.reduce((s, l) => s + l.chance, 0);
  return (
    <Feature id="overtake" race={race.id} title={TITLE} say={overtakeSay(q, last)}
      facts={[{ value: pct(q.chance), label: `Chance on lap ${q.lap}` }, { value: pct(q.usual), label: "Usual rate for this gap here" }, { value: `${passes} of ${all}`, label: "Such laps in this race ended with a pass" }, { value: sum.toFixed(1), label: "Passes that the chances add up to" }]}
      notes={<details>
        <summary>What the chance knows, and what it does not</summary>
        <div>
          <p>It is worked out for every lap on a clear track that a car begins less than {data.close} second behind the next one, from what was known at that moment: the usual rate for that gap at this circuit, both cars' pace so far, the gap, tyres, and whether the car ahead is held up itself. It learned from {data.learned[0]} to {data.learned[1]} only.</p>
          <p>Which laps had a clear track is settled after the race, with the same rule as in the race simulation. That decides which laps are listed here, not what their chance is.</p>
          <p>It does not know about a drag reduction system that is switched off, a damaged car, a driver who is saving tyres or fuel, or orders from the pit wall. A pass during a stop, or of a car that was failing, does not count.</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="who">
          {[q.back, q.front].map((c, i) => people.get(c) && <span className="duo" key={c}><Helmet who={people.get(c)!} number turned={i === 1} /><span><b>{last(c)}</b><br /><small>{i ? "ahead" : `${secs(q.gap, 1)} behind`}</small> <Tyre kind={i ? q.front_kind : q.back_kind} /> <small>{(i ? q.front_age : q.back_age) ?? "?"} laps old</small></span></span>)}
          <div className="choose"><label className="versus"><span>Driver</span><select value={who} onChange={(e) => { only(e.target.value); const r = runs.find((x) => !e.target.value || x[0].back === e.target.value || x[0].front === e.target.value); if (r) take(r); }}><option value="">Everyone</option>{codes.map((c) => <option key={c} value={c}>{last(c)}</option>)}</select></label></div>
        </div>
        <div className="diagnose">
          <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={`The circuit at the start of lap ${q.lap}: ${last(q.back)} ${secs(q.gap, 1)} behind ${last(q.front)}`} /><p className="cap">Both cars when lap {q.lap} began.</p></div>
          <div className="moves-list">
            <h2 className="sub">{run.length} {run.length === 1 ? "lap" : "laps"} in a row</h2>
            <div className="odds" role="group" aria-label="Laps of this duel">
              {run.map((r, i) => <button key={r.lap} aria-pressed={r === q} onClick={() => look(i)} aria-label={`Lap ${r.lap}: ${pct(r.chance)}${r.passed ? ", passed" : ""}`}><i style={{ height: `${Math.max(2, r.chance * 100)}%` }} className={r.passed ? "hit" : undefined} /><b>{pct(r.chance)}</b><small>{r.lap}</small></button>)}
            </div>
            <p className="cap">Chance of a pass, lap by lap. A white bar is a lap on which it happened.</p>
            <div className="cta"><a className="b dark" href={replayLink(race.id, { lap: q.lap, d: q.back })}>Watch the lap</a></div>
          </div>
        </div>
        <h2 className="sub pad">{who ? `Duels of ${last(who)}` : `The ${list.length} duels with the highest chances, of ${runs.length}`}</h2>
        <ol className="duels">
          {list.map((r) => { const best = r.reduce((a, b) => (b.chance > a.chance ? b : a)), end = r[r.length - 1]; return (
            <li key={`${r[0].lap}${r[0].back}${r[0].front}`}><button aria-pressed={r === run} onClick={() => take(r)}><span className="n">{r[0].lap}{r.length > 1 ? `–${end.lap}` : ""}</span><b>{r[0].back} behind {r[0].front}</b><span className="axis"><i style={{ left: 0, width: `${best.chance * 100}%` }} /></span><small>{pct(best.chance)}</small><b>{end.passed ? "passed" : "held"}</b></button></li>
          ); })}
        </ol>
      </div>
    </Feature>
  );
}
