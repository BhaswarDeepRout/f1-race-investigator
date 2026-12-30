import { useEffect, useMemo, useState } from "react";
import { answer, chances, investigate, next, UNSURE, type Brain } from "../lib/agent";
import type { Slow, SlowLap } from "../lib/data";
import { cap, CHECK, differences, fact, LOOKS, readingSay, slowSay, slowest } from "../lib/cases";
import score from "../lib/looks.json";
import { personOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { hinted, keep, recall, useSettings } from "../lib/settings";
import { secs } from "../lib/say";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

const TITLE = "Why is this car slow?";
export default function WhySlow({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Slow>(shown && `races/${shown.race.id}-slow.json`), brain = useData<Brain>("slow-reader.json");
  return shown && data && brain ? <Page key={shown.race.id} {...shown} data={data} brain={brain} query={query} /> : <Loading race={race} title={TITLE} />;
}
const lossColor = (v: number) => (v > 0.4 ? "#ff3b2e" : v > 0.15 ? "#c91008" : v > 0.05 ? "#7d0a05" : "#4b4a52");

function Page({ race, circuit, people, data, brain, query }: Shown & { data: Slow; brain: Brain; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, { motion } = useSettings();
  const codes = useMemo(() => [...people.keys()].filter((c) => data.laps.some((l) => l.code === c)), [people, data]);
  const [code, driver] = useState(() => {
    const open = (c: string) => slowest(data, c).some((q) => !q.facts.length && q.where), asked = [query.get("d"), recall("driver")].find((c) => c && codes.includes(c));
    // Nobody chosen yet: a driver with a lap that the timing data does not explain, if the winner has none.
    return asked && (query.get("d") || !hinted("driver") || open(asked)) ? asked : codes.find(open) ?? asked ?? codes[0];
  });
  useShows([code], codes);
  const laps = useMemo(() => slowest(data, code), [data, code]);
  // Opens on a lap that the timing data does not explain, when there is one: those are the ones worth asking about.
  const begin = (q: SlowLap[]) => (q.find((l) => l.lap === Number(query.get("lap"))) ?? q.find((l) => !l.facts.length && l.where) ?? q[0]).lap;
  const [lap, choose] = useState(() => begin(laps)), l = laps.find((x) => x.lap === lap) ?? laps[0];
  const [open, set] = useState<ReadonlySet<number>>(() => new Set(brain.start)), [running, run] = useState(false);
  const clear = () => { set(new Set(brain.start)); run(false); };
  const names = Object.keys(data.checks), p = useMemo(() => chances(brain, l, open), [brain, l, open]), order = p.map((v, i) => [data.causes[i], v] as [string, number]).filter((_, i) => brain.kinds.includes(i) && !l.out.includes(i)).sort((a, b) => b[1] - a[1]);
  const opened = open.size - brain.start.length, explained = l.facts.length > 0, finished = next(brain, l, open) === null, said = data.causes[answer(brain, p)], looks = finished && said !== UNSURE ? said : "";
  const kind = looks ? (score.kinds as Record<string, { said: number; right: number }>)[looks] : null;
  useEffect(() => {
    if (!running) return;
    const t = setTimeout(() => { const k = next(brain, l, open); if (k === null) run(false); else set(new Set([...open, k])); }, motion ? 700 : 0);
    return () => clearTimeout(t);
  }, [running, open, brain, l, motion]);
  const alone = useMemo(() => investigate(brain, l), [brain, l]);
  const pieces = useMemo(() => (l.where ? l.where.map((v, i) => ({ from: i / l.where!.length, to: (i + 1) / l.where!.length, color: lossColor(v), wide: v > 0.15 ? 11 : 6 })) : []), [l]);
  const strong = useMemo(() => new Set(l.where ? circuit.corners.filter((c) => l.where![Math.min(l.where!.length - 1, Math.floor(c.at * l.where!.length))] > 0.15).map((c) => c.name) : []), [l, circuit]);
  const { canvas } = useTrack(circuit, pieces, strong, undefined, undefined, { key: `${code}${lap}`, ms: 1000 }), who = people.get(code)!;
  const at = names.map((_, k) => data.opening + Object.values(data.checks).slice(0, k).reduce((a, b) => a + b, 0));
  const pick = (c: string) => { driver(c); keep("driver", c); const q = slowest(data, c); choose((q.find((x) => !x.facts.length && x.where) ?? q[0]).lap); clear(); };
  return (
    <Feature id="slow" race={race.id} title={TITLE} say={slowSay(l, last, looks, finished)}
      facts={[{ value: secs(l.loss, 1), label: `Lost on lap ${l.lap}` }, { value: data.laps.filter((x) => x.facts.length).length, label: `Of ${data.laps.length} slow laps are explained by the timing data` }, { value: explained ? 0 : alone.order.length, label: explained ? "Questions left, because the timing data explains the lap" : "More checks that are needed on this lap" }]}
      notes={<details>
        <summary>What it looks like, and why that is not a cause</summary>
        <div>
          <p>The timing data always comes first. When it shows a pit stop, a flag, rain that slowed the field or a slower car that held this one up, the page says so and stops there.</p>
          <p>For the other laps, nobody writes down why a car was slow. So a small decision tree learned from artificial faults: normal laps of 2018 to 2022 in which one thing was made worse by a known amount, without the circuits of this app. It asks a few questions, and each one opens a check. It never says anything that the timing data can show or rules out.</p>
          <p>Above {Math.round(brain.limit * 100)}% certainty, a limit chosen on the artificial faults of 2023, the page says which of them this lap looks most like. That is right for {Math.round(score.right_when_it_does * 100)}% of the artificial faults in three unseen races for which it says something. Only the driver mistake could be tried on real laps, with older ones that race control noted. So what a lap looks like is never called its cause.</p>
          <p>A lap is slow here when it is at least {data.slow} s off the driver's best laps on the same kind of tyre within 12 laps, after taking out fuel and track.</p>
        </div>
      </details>}>
      <div className="chase whyslow">
        <div className="who">
          <span className="duo"><Helmet who={who} number /><span><b>{last(code)}</b><br /><Plate year={year} team={who.team} /></span></span>
          <div className="choose">
            <label className="versus"><span>Driver</span><select value={code} onChange={(e) => pick(e.target.value)}>{codes.map((c) => <option key={c} value={c}>{last(c)}</option>)}</select></label>
            <label className="versus"><span>Lap</span><select value={l.lap} onChange={(e) => { choose(Number(e.target.value)); clear(); }}>{laps.map((x) => <option key={x.lap} value={x.lap}>{x.lap}, +{x.loss.toFixed(1)} s</option>)}</select></label>
          </div>
        </div>
        <div className="diagnose">
          <div className="field">
            <canvas ref={canvas} className="plan" role="img" aria-label={l.where ? "The circuit, more red where this lap lost more time" : "The circuit. Too much telemetry is missing to show where time was lost"} />
            <p className="cap">{l.where ? "More red: more time lost there on this lap." : "Too much telemetry is missing on this lap to show where the time was lost."}</p>
          </div>
          <div className="causes" aria-live="polite">
            {explained ? (
              <>
                <h2 className="sub">The timing data shows it</h2>
                <ul className="shown">{l.facts.map((f) => <li key={f}>{cap(fact(f))}</li>)}</ul>
                <p className="cap">These are facts of this lap, so nothing is guessed. The checks below still show what each one reads.</p>
                <div className="cta"><a className="b" href={replayLink(race.id, { lap: l.lap, d: code })}>Watch the lap</a></div>
              </>
            ) : (
              <>
                <h2 className="sub">{looks ? `Looks most like our artificial ${LOOKS[looks]}` : finished ? "Like none of our artificial faults" : "What it looks like so far"}</h2>
                {looks && kind ? <p className="cap">When this was said about an artificial fault in three unseen races, it was right {kind.right} of {kind.said} times. {looks === "driver mistake" ? `On real laps of 2018 to 2023, it said this for ${score.real.named} of ${score.real.noted} on which race control noted a spin or a car off the track, and for ${score.real.others_named} of ${score.real.others} others.` : "No real lap has a known cause of this kind to check it against."}</p> : !finished && <p className="cap">Shares of our artificial faults with the same answers so far.</p>}
                {finished && <><p className="cap">Measured differently on this lap:</p><ul className="differs">{differences(l).map((x) => <li key={x}>{x}.</li>)}</ul></>}
                {!finished && <ol>{order.slice(0, 5).map(([c, v]) => <li key={c}><span>{cap(LOOKS[c] ?? "none of them")}</span><i><em style={{ width: `${v * 100}%` }} /></i><b>{Math.round(v * 100)}%</b></li>)}</ol>}
                <div className="cta">
                  <button className="b" disabled={running || finished} onClick={() => run(true)}>{running ? "Investigating" : opened > 0 && !finished ? "Go on" : "Find out step by step"}</button>
                  <button className="b dark" disabled={!opened} onClick={clear}>Start again</button>
                  <a className="b dark" href={replayLink(race.id, { lap: l.lap, d: code })}>Watch the lap</a>
                </div>
              </>
            )}
          </div>
        </div>
        <ul className="checks">
          {names.map((n, k) => { const seen = open.has(k), v = l.x.slice(at[k], at[k] + data.checks[n]); return (
            <li key={n}><button aria-pressed={seen} disabled={seen || running} onClick={() => { set(new Set([...open, k])); }}>
              <b>{CHECK[n]}</b><span>{seen ? readingSay(n, v, !!l.can[k]) : "Open this check"}</span></button></li>
          ); })}
        </ul>
      </div>
    </Feature>
  );
}
