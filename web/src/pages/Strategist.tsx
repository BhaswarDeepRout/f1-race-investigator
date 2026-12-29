import { useEffect, useMemo, useState } from "react";
import { TYRES } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { allowed, doubt, finishers, nextMoment, opening, played, view as look } from "../lib/plans";
import { keep, recall } from "../lib/settings";
import { list, ordinal, STATE, strategistSay } from "../lib/say";
import type { Kind, Stop, StrategyFile } from "../lib/strategy";
import type { Runner } from "../lib/trackview";
import { Helmet, Outline, Tyre, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { StintBar, stintsOf } from "../ui/stints";
import { cannot, Simulated, startWith, NoPlan } from "../ui/Simulated";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

const TITLE = "Beat the strategist", NONE = new Set<string>();
export default function Strategist({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<StrategyFile>(shown && `races/${shown.race.id}-strategy.json`);
  if (shown && data?.mixed) return <NoPlan key={shown.race.id} id="strategist" title={TITLE} {...shown} />;
  return shown && data ? <Page key={shown.race.id} {...shown} f={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, f, query }: Shown & { f: StrategyFile; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, from = opening(f), cars = useMemo(() => finishers(f).sort((a, b) => last(a).localeCompare(last(b))), [f]); // eslint-disable-line react-hooks/exhaustive-deps
  const [me, pick] = useState(() => { const d = query.get("d") ?? recall("driver"); return d && cars.includes(d) ? d : startWith("game", f.id, cars); });
  useShows([me], cars);
  const [stops, change] = useState<Stop[]>([]), [lap, go] = useState(from);
  const again = (code = me) => { pick(code); change([]); go(from); keep("driver", code); };
  const v = useMemo(() => look(f, me, stops, lap), [f, me, stops, lap]), over = lap >= f.total, can = allowed(v), mineAt = v.cars.findIndex((x) => x.me), near = v.cars.slice(Math.max(0, mineAt - 4), mineAt + 5);
  const result = useMemo(() => (over ? played(f, me, stops) : null), [over, f, me, stops]), why = result && doubt(result), shut = cannot("game", f.id, me);
  const drive = (n: number) => go(nextMoment(f, lap, v.need.sets ? Math.max(1, Math.min(n, v.left - 2 * v.need.sets - 1)) : n));
  const box = (kind: Kind) => { change([...stops, { lap: lap + 1, kind, age: 1 }]); go(lap + 1); };
  const free = (kind: Kind) => change([...stops, { lap, kind, age: 1, free: true }]);
  const empty = useMemo(() => [], []), { canvas, view } = useTrack(circuit, empty, NONE, [40, 40]), usual = circuit.lap.time * 1.04;
  useEffect(() => {
    if (!view.current) return;
    // Everyone close enough, as many seconds up or down the road as the gap at the line.
    view.current.runners = (): Runner[] => near.filter((x) => Math.abs(x.gap) < usual * 0.45).sort((a, b) => Number(b.me) - Number(a.me)).slice(0, 5).map((x) => ({ code: x.code, team: teamOf(year, people.get(x.code)!.team), second: people.get(x.code)!.second, ghost: false, at: 0.5 - x.gap / usual }));
    view.current.paint();
  }, [v]); // eslint-disable-line react-hooks/exhaustive-deps
  const drove = f.cars[me].tyre.slice(0, from), letters = Array.from({ length: lap }, (_, i) => { let k = i < from ? drove[i] : drove[from - 1]; for (const s of stops) if (i >= s.lap) k = s.kind; return k; }).join(""), fresh = [...f.cars[me].fresh.filter((n) => n <= from), ...stops.map((s) => s.lap + 1).filter((n) => n <= lap)];
  const rule = v.need.sets ? `Still needed: ${v.need.sets} more ${v.need.sets === 1 ? "set" : "sets"} of tyres${v.need.kind ? ", at least one of another kind" : ""}.` : "Your tyres already follow the rules of this race.";
  const say = shut ? `${last(me)} cannot be simulated in this race: the game does not give the real result for the plan that was really driven${shut === "wide" ? ", or only with a range that is too wide" : ""}. Choose another driver to play.` : result ? strategistSay(last(me), result) : `End of lap ${lap} of ${f.total}. ${last(me)} is ${ordinal(v.place)}, on ${TYRES[v.tyre].toLowerCase()} tyres${v.age ? ` that are ${v.age} ${v.age === 1 ? "lap" : "laps"} old` : " that are new"}. A stop now costs about ${v.stop.cost.toFixed(0)} s and could lead to ${v.stop.low === v.stop.high ? ordinal(v.stop.low) : `${ordinal(v.stop.low)} to ${ordinal(v.stop.high)}`} place. ${rule}`;
  const wear = v.wear.filter((w) => w.cost > 0.005);
  return (
    <Feature id="strategist" race={race.id} title={TITLE} say={say}
      facts={shut ? undefined : result ? [
        { value: why ? "Not shown" : result.mine.low === result.mine.high ? ordinal(result.mine.low) : `${ordinal(result.mine.low)} to ${ordinal(result.mine.high)}`, label: `${last(me)} with your plan, 8 of 10 runs` },
        { value: result.real.low === result.real.high ? ordinal(result.real.low) : `${ordinal(result.real.low)} to ${ordinal(result.real.high)}`, label: "The real plan in this game" },
        { value: ordinal(result.truth), label: "On the road in the race" },
        { value: String(stops.length), label: "Changes of tyres you made", mark: <span className="mark"><Outline id={race.id} /></span> },
      ] : [
        { value: ordinal(v.place), label: `${last(me)}, end of lap ${lap}`, mark: <Helmet who={people.get(me)!} number /> },
        { value: String(v.left), label: "Laps to go" },
        { value: `${v.stop.cost.toFixed(0)} s`, label: "Cost of a stop now" },
        { value: STATE[v.state], label: "On this lap" },
      ]}
      notes={<details>
        <summary>What you see, and what you do not</summary>
        <div>
          <p>Everything on the page comes from the laps up to the one you are on, and from earlier seasons: places, gaps, tyres, flags, and how pace, wear and stops look so far. A test changes the rest of the race and checks that nothing here changes. The game starts on lap {from}, because pace cannot be judged before.</p>
          <p>Your car is simulated with what is known on each lap. All other cars drive as they really did and do not react to you. At the end, your plan and the real plan are each driven 200 times, and the range leaves out the best and the worst tenth. Which cars cannot be simulated was worked out beforehand from the whole race. Nothing else on the page looks ahead. {f.rules?.words}{f.dry ? "" : " In the rain, tyre wear cannot be told apart from the changing track, so it plays no part here."}</p>
        </div>
      </details>}>
      <div className="chase game">
        <div className="who">
          <label className="versus">Driver<select value={me} onChange={(e) => again(e.target.value)}>{cars.map((c) => <option key={c} value={c}>{last(c)}</option>)}</select></label>
          <div className="sets plans"><p><b>Yours</b><StintBar stints={stintsOf(letters, fresh)} total={f.total} at={lap} /></p>{over && <p><b>Real</b><StintBar stints={stintsOf(f.cars[me].tyre, f.cars[me].fresh)} total={f.total} /></p>}</div>
        </div>
        {shut && <Simulated kind="game" race={f.id} cars={cars} people={people} last={last} pick={again} />}
        <div hidden={!!shut}><div className="pitwall">
          <ol className="near" aria-label="Cars around you">
            {near.map((x) => <li key={x.code} className={x.me ? "me" : undefined}><span className="n">{x.place}</span><Helmet who={people.get(x.code)!} /><b>{x.code}</b><Tyre kind={x.tyre} /><small>{x.age}</small><span className="gap">{x.me ? "you" : `${x.gap < 0 ? "−" : "+"}${Math.abs(x.gap).toFixed(1)}`}</span></li>)}
          </ol>
          <div className="field">
            <canvas ref={canvas} className="plan" role="img" aria-label={`The ${race.event} circuit as raced in ${circuit.year}, with the cars closest to ${last(me)}`} />
            <p className={v.state === "g" ? "flag" : v.state === "r" ? "flag stopped" : "flag caution"}>{over ? "Finished" : STATE[v.state]}</p>
          </div>
        </div>
        <div className="calls" aria-live="polite">
          {over ? <button className="b" onClick={() => again()}>Play again</button> : v.free ? <>
            <p>The race is stopped. New tyres cost no time now.</p>{v.kinds.map((k) => <button key={k} className="b" onClick={() => free(k)}>New {TYRES[k].toLowerCase()}</button>)}<button className="b dark" onClick={() => drive(1)}>Keep these</button>
          </> : <>
            {!v.forced && <><button className="b dark" onClick={() => drive(1)}>Stay out 1 lap</button><button className="b dark" onClick={() => drive(5)}>Stay out 5 laps</button></>}
            {v.left > 1 && can.map((k) => <button key={k} className="b" onClick={() => box(k)}>Box for {TYRES[k].toLowerCase()}</button>)}
            {v.left <= 1 && <button className="b dark" onClick={() => drive(1)}>To the flag</button>}
            {v.forced && <p>The rules of this race leave only a stop now.</p>}
          </>}
        </div>
        <p className="cap pad" style={{ paddingTop: 8, paddingBottom: 14 }}>{over ? "The race is over, so the real plan can be shown." : `Box means at the end of the next lap. Staying out stops early when a flag comes out.${wear.length ? ` So far, 10 laps cost about ${list(wear.map((w) => `${w.cost.toFixed(1)} s on ${TYRES[w.kind].toLowerCase()}`))} tyres.` : ""}`}</p></div>
      </div>
    </Feature>
  );
}
