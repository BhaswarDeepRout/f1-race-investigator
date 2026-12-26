import { useEffect, useMemo, useState } from "react";
import { answer, chances, investigate, next, type Brain } from "../lib/agent";
import type { Slow, SlowLap } from "../lib/data";
import { cap, CHECK, fact, readingSay, slowSay, slowest } from "../lib/cases";
import { personOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { keep, recall, useSettings } from "../lib/settings";
import { secs } from "../lib/say";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "Why is this car slow?";
export default function WhySlow({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Slow>(shown && `races/${shown.race.id}-slow.json`), brain = useData<Brain>("slow-agent.json");
  return shown && data && brain ? <Page key={shown.race.id} {...shown} data={data} brain={brain} query={query} /> : <Loading race={race} title={TITLE} />;
}
const lossColor = (v: number) => (v > 0.4 ? "#ff3b2e" : v > 0.15 ? "#c91008" : v > 0.05 ? "#7d0a05" : "#4b4a52");

function Page({ race, circuit, people, data, brain, query }: Shown & { data: Slow; brain: Brain; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, { motion } = useSettings();
  const codes = useMemo(() => [...people.keys()].filter((c) => data.laps.some((l) => l.code === c)), [people, data]);
  const [code, driver] = useState(() => [query.get("d"), recall("driver"), codes[0]].find((c) => c && codes.includes(c))!);
  const laps = useMemo(() => slowest(data, code), [data, code]);
  // Opens on a lap that the timing data does not explain, when there is one: those are the ones worth asking about.
  const begin = (q: SlowLap[]) => (q.find((l) => l.lap === Number(query.get("lap"))) ?? q.find((l) => !l.facts.length && l.where) ?? q[0]).lap;
  const [lap, choose] = useState(() => begin(laps)), l = laps.find((x) => x.lap === lap) ?? laps[0];
  const [open, set] = useState<ReadonlySet<number>>(() => new Set(brain.start)), [running, run] = useState(false), [done, end] = useState(false);
  const clear = () => { set(new Set(brain.start)); run(false); end(false); };
  const names = Object.keys(data.checks), p = useMemo(() => chances(brain, l, open), [brain, l, open]), order = p.map((v, i) => [data.causes[i], v] as [string, number]).filter((_, i) => !l.out.includes(i)).sort((a, b) => b[1] - a[1]);
  const opened = open.size - brain.start.length, explained = l.facts.length > 0, said = data.causes[answer(brain, p)], sure = said === order[0][0] && order[0][1] >= brain.limit;
  useEffect(() => {
    if (!running) return;
    const t = setTimeout(() => { const k = next(brain, l, open); if (k === null) { run(false); end(true); } else set(new Set([...open, k])); }, motion ? 700 : 0);
    return () => clearTimeout(t);
  }, [running, open, brain, l, motion]);
  const alone = useMemo(() => investigate(brain, l), [brain, l]);
  const pieces = useMemo(() => (l.where ? l.where.map((v, i) => ({ from: i / l.where!.length, to: (i + 1) / l.where!.length, color: lossColor(v), wide: v > 0.15 ? 11 : 6 })) : []), [l]);
  const strong = useMemo(() => new Set(l.where ? circuit.corners.filter((c) => l.where![Math.min(l.where!.length - 1, Math.floor(c.at * l.where!.length))] > 0.15).map((c) => c.name) : []), [l, circuit]);
  const { canvas } = useTrack(circuit, pieces, strong), who = people.get(code)!;
  const at = names.map((_, k) => data.opening + Object.values(data.checks).slice(0, k).reduce((a, b) => a + b, 0));
  const pick = (c: string) => { driver(c); keep("driver", c); const q = slowest(data, c); choose((q.find((x) => !x.facts.length && x.where) ?? q[0]).lap); clear(); };
  return (
    <Feature id="slow" race={race.id} title={TITLE} say={slowSay(l, last, opened, [said, order[0][1]], brain.limit, done)}
      facts={[{ value: secs(l.loss, 1), label: `Lost on lap ${l.lap}` }, { value: data.laps.filter((x) => x.facts.length).length, label: `Of ${data.laps.length} slow laps are explained by the timing data` }, { value: explained ? 0 : alone.order.length, label: explained ? "Checks the agent opens here, because the timing data explains the lap" : "More checks that the agent opens on this lap" }]}
      notes={<details>
        <summary>How the agent learned, and what it does not know</summary>
        <div>
          <p>Nobody writes down why a car was slow, so the agent learned from artificial faults: normal laps of 2018 to 2022 in which one thing was made worse by a known amount. The circuits of this app were kept out. One small network names the cause from the open checks, and another chooses the next check. Both run in your browser.</p>
          <p>The timing data always comes first. When it shows a pit stop, a flag, rain that slowed the field or a slower car that held this one up, the page says so and the network is not asked. Otherwise the network may never name a cause that the timing data rules out, and it must be at least {Math.round(brain.limit * 100)}% sure. That limit was chosen on three other races. Below it, the answer is "not enough evidence".</p>
          <p>Artificial faults alone prove nothing about a real race. That is why the network is also tried on real laps whose cause is known, without being told it. A loss of power, a damaged car or a driver who was told to save fuel cannot be checked with public data.</p>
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
                <h3 className="sub">The timing data shows it</h3>
                <ul className="shown">{l.facts.map((f) => <li key={f}>{cap(fact(f))}</li>)}</ul>
                <p className="cap">These are facts of this lap, so the network is not asked. The checks below still show what each one reads.</p>
                <div className="cta"><a className="b" href={replayLink(race.id, { lap: l.lap, d: code })}>Watch the lap</a></div>
              </>
            ) : (
              <>
                <h3 className="sub">{sure ? cap(said) : "Not enough evidence"}</h3>
                <p className="cap">How sure the network is. It names a cause only from {Math.round(brain.limit * 100)}%.</p>
                <ol style={{ "--limit": `${brain.limit * 100}%` } as React.CSSProperties}>{order.slice(0, 5).map(([c, v], i) => <li key={c} className={i === 0 && sure ? "top" : undefined}><span>{cap(c)}</span><i><em style={{ width: `${v * 100}%` }} /></i><b>{Math.round(v * 100)}%</b></li>)}</ol>
                {l.out.length > 0 && <p className="cap">Ruled out by the timing data: {l.out.map((k) => data.causes[k]).join(", ")}.</p>}
                {done && <p className="cap">The agent stopped by itself after {opened} more {opened === 1 ? "check" : "checks"}.</p>}
                <div className="cta">
                  <button className="b" disabled={running || done} onClick={() => run(true)}>{running ? "Investigating" : opened && !done ? "Let the agent go on" : "Let the agent choose"}</button>
                  <button className="b dark" disabled={!opened && !done} onClick={clear}>Start again</button>
                  <a className="b dark" href={replayLink(race.id, { lap: l.lap, d: code })}>Watch the lap</a>
                </div>
              </>
            )}
          </div>
        </div>
        <ul className="checks">
          {names.map((n, k) => { const seen = open.has(k), v = l.x.slice(at[k], at[k] + data.checks[n]); return (
            <li key={n}><button aria-pressed={seen} disabled={seen || running} onClick={() => { set(new Set([...open, k])); end(false); }}>
              <b>{CHECK[n]}</b><span>{seen ? readingSay(n, v, !!l.can[k]) : "Open this check"}</span></button></li>
          ); })}
        </ul>
      </div>
    </Feature>
  );
}
