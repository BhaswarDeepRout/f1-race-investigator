import { useDeferredValue, useEffect, useMemo, useState } from "react";
import { pairColors } from "../lib/color";
import { TYRES } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { compare, finishers, historyOf, legal, raced, realPlan, refused } from "../lib/plans";
import { keep, recall } from "../lib/settings";
import { ordinal, whatIfSay } from "../lib/say";
import type { Kind, Stop, StrategyFile } from "../lib/strategy";
import type { Runner } from "../lib/trackview";
import { useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { StintBar, stintsOf } from "../ui/stints";
import { useTrack } from "../ui/useTrack";

const TITLE = "What if they'd pitted earlier?", NONE = new Set<string>();
export default function WhatIf({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<StrategyFile>(shown && `races/${shown.race.id}-strategy.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} f={data} query={query} /> : <Loading race={race} title={TITLE} />;
}
const same = (a: Stop[], b: Stop[]) => a.length === b.length && a.every((s, i) => s.lap === b[i].lap && s.kind === b[i].kind);

function Page({ race, circuit, people, f, query }: Shown & { f: StrategyFile; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, cars = useMemo(() => finishers(f), [f]), kinds = useMemo(() => raced(f), [f]);
  const [me, pick] = useState(() => { const d = query.get("d") ?? recall("driver"); return d && cars.includes(d) ? d : cars[0]; });
  const real = useMemo(() => realPlan(f, me, 1), [f, me]);
  /** To begin with, the first stop that is not free comes five laps earlier, if that is allowed. */
  const first = useMemo(() => {
    const i = real.stops.findIndex((s) => !s.free), early = real.stops.map((s, k) => (k === i ? { ...s, lap: Math.max(2, s.lap - 5) } : s));
    return i >= 0 && !refused(f, historyOf(f, me, 1), { ...real, stops: early }, 1) ? early : real.stops;
  }, [real, f, me]);
  const [stops, change] = useState<Stop[]>(first), [lap, look] = useState(f.total);
  useEffect(() => { change(first); look(f.total); }, [first, f]);
  const plan = { ...real, stops }, no = refused(f, historyOf(f, me, 1), plan, 1), shown = useDeferredValue(no ? real.stops : stops);
  // Both plans start from the real race, on the lap before they first differ.
  const from = Math.max(1, Math.min(...[...real.stops, ...shown].map((s) => s.lap), f.total) - 1);
  const later = (s: Stop[]) => ({ start: f.cars[me].tyre[from - 1] as Kind, age: f.cars[me].age[from - 1], stops: s.filter((x) => x.lap > from) });
  const result = useMemo(() => compare(f, me, later(shown), later(real.stops), from, "whole"), [f, me, shown, real, from]); // eslint-disable-line react-hooks/exhaustive-deps
  const lines = result.lead;
  const at = Math.max(from, Math.min(lap, from + lines.length)), ahead = at > from ? lines[at - from - 1] : 0, team = people.get(me)!.team, usual = circuit.lap.time * 1.04;
  const empty = useMemo(() => [], []), { canvas, view } = useTrack(circuit, empty, NONE, [40, 40]), colors = pairColors(teamOf(year, team).main, "#ffffff");
  useEffect(() => {
    if (!view.current) return;
    // The car that is ahead stands a little after the line, and the other as many seconds behind it.
    const lead = 0.12, gap = Math.min(0.9, Math.abs(ahead) / usual), who = people.get(me)!, t = teamOf(year, team);
    view.current.runners = (): Runner[] => [{ code: "Your plan", team: t, second: who.second, ghost: false, at: ahead >= 0 ? lead : lead - gap }, { code: "Real plan", team: t, second: who.second, ghost: true, at: ahead >= 0 ? lead - gap : lead }];
    view.current.paint();
  }, [ahead, me, people, team, usual, view, year]);
  const top = Math.max(5, ...lines.map(Math.abs)), X = (n: number) => ((n - from) / Math.max(1, f.total - from)) * 1000, Y = (v: number) => 90 - (v / top) * 78, fresh = (s: Stop[]) => s.map((x) => x.lap + 1);
  const letters = (s: Stop[]) => { let k: string = real.start; const by = new Map(s.map((x) => [x.lap, x.kind])); return Array.from({ length: f.total }, (_, i) => { if (by.has(i)) k = by.get(i)!; return k; }).join(""); };
  const set = (i: number, x: Partial<Stop>) => change(stops.map((s, k) => (k === i ? { ...s, ...x, ...(x.kind && x.kind !== s.kind ? { age: 1 } : {}) } : s)).sort((a, b) => a.lap - b.lap));
  const word = (s: { low: number; high: number }) => (s.low === s.high ? ordinal(s.low) : `${ordinal(s.low)} to ${ordinal(s.high)}`);
  return (
    <Feature id="what-if" race={race.id} title={TITLE} say={no ? `This plan cannot be shown. ${no}` : whatIfSay(me, last, result, same(shown, real.stops))}
      facts={[
        { value: word(result.mine), label: `${last(me)} with your plan, 8 of 10 runs` },
        { value: word(result.real), label: "The real plan, 8 of 10 runs" },
        { value: ordinal(result.truth), label: "On the road in the race" },
        { value: result.gain ? `${result.gain.mid >= 0 ? "−" : "+"}${Math.abs(result.gain.mid).toFixed(0)} s` : "–", label: result.gain ? "Race time, most likely" : "Not the same number of laps" },
      ]}
      notes={<details>
        <summary>How this is worked out</summary>
        <div>
          <p>One car drives the race again, lap by lap, with its own true race pace, the tyre wear, the usual cost of a stop in this race and the cost of following another car. When it catches a car, how much faster it is and how hard passing was here in earlier seasons decide whether it gets by. All other cars keep their real times. Safety cars, flags and penalties happen as they did.</p>
          <p>Each plan is driven 200 times with the same luck for both. The range leaves out the best and the worst tenth. {f.rules?.words}{f.dry ? "" : " Tyre wear could not be measured in the rain, so only the time in the pits and the traffic change here."}</p>
        </div>
      </details>}>
      <div className="chase whatif">
        <div className="who">
          <label className="versus">Driver<select value={me} onChange={(e) => { pick(e.target.value); keep("driver", e.target.value); }}>{cars.map((c) => <option key={c} value={c}>{last(c)}</option>)}</select></label>
          <button className="b dark" onClick={() => change(real.stops)} disabled={same(stops, real.stops)}>Back to the real plan</button>
        </div>
        <div className="sets plans">
          <p><b>Yours</b><StintBar stints={stintsOf(letters(stops), fresh(stops))} total={f.total} at={at} /></p>
          <p><b>Real</b><StintBar stints={stintsOf(letters(real.stops), fresh(real.stops))} total={f.total} at={at} /></p>
        </div>
        <div className="stops-edit">
          {stops.map((s, i) => s.free ? <p key={i} className="cap">Lap {s.lap}, red flag: new {TYRES[s.kind].toLowerCase()} tyres without a pit stop. This stays as it was.</p> : (
            <fieldset key={i}>
              <legend>Stop {stops.slice(0, i + 1).filter((x) => !x.free).length}, end of lap {s.lap}</legend>
              <input type="range" min={2} max={f.total - 1} value={s.lap} aria-label={`Lap of stop ${i + 1}`} onChange={(e) => set(i, { lap: Number(e.target.value) })} />
              <div className="zoom" role="group" aria-label="New tyres">{kinds.filter((k) => k.known || k.kind === s.kind).map((k) => <button key={k.kind} aria-pressed={k.kind === s.kind} onClick={() => set(i, { kind: k.kind })}>{TYRES[k.kind]}</button>)}
                {legal(f, historyOf(f, me, 1), stops.filter((_, k) => k !== i)) && <button onClick={() => change(stops.filter((_, k) => k !== i))}>Skip this stop</button>}</div>
            </fieldset>
          ))}
          {no && <p className="odd" role="status">{no}</p>}
        </div>
        <div className="field">
          <canvas ref={canvas} className="plan" role="img" aria-label={`The ${race.event} circuit as raced in ${circuit.year}. After lap ${at}, your plan is ${Math.abs(ahead).toFixed(1)} seconds ${ahead >= 0 ? "ahead of" : "behind"} the real plan.`} />
          <div className="live"><b>{Math.abs(ahead).toFixed(1)} s</b><span>{Math.abs(ahead) < 0.05 ? "level" : ahead > 0 ? "your plan ahead" : "the real plan ahead"} after lap {at}</span></div>
        </div>
        <div className="gapline">
          <svg viewBox="0 0 1000 180" preserveAspectRatio="none" aria-hidden="true">
            <line x1="0" x2="1000" y1="90" y2="90" stroke="#a3a1a6" vectorEffect="non-scaling-stroke" />
            <polyline points={[[from, 0], ...lines.map((v, i) => [from + i + 1, v])].map(([n, v]) => `${X(n).toFixed(1)},${Y(v).toFixed(1)}`).join(" ")} fill="none" stroke={colors.a} strokeWidth="3" vectorEffect="non-scaling-stroke" />
            <line x1={X(at)} x2={X(at)} y1="4" y2="176" stroke="#fff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
          <span>Your plan ahead</span><span className="low">Real plan ahead</span>
          <input type="range" min={from} max={f.total} value={at} aria-label="Lap to look at" aria-valuetext={`After lap ${at}`} onChange={(e) => look(Number(e.target.value))} />
        </div>
        <p className="cap" style={{ paddingBottom: 8 }}>The middle of the 200 pairs of runs, lap {from} to {f.total}, up to {top.toFixed(0)} s apart. Move along it to see the two cars on the track.</p>
      </div>
    </Feature>
  );
}
