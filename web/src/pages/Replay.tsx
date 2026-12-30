import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import type { Circuit, RaceFile, Traces } from "../lib/data";
import { day, lapTime } from "../lib/format";
import { personOf } from "../lib/grid";
import { BEHIND, type Replay as Engine, type Snapshot } from "../lib/replay";
import { replayLink } from "../lib/route";
import { keep, recall, useSettings } from "../lib/settings";
import drawn from "../lib/drawn.json";
import accuracy from "../lib/accuracy.json";
import { speedOf } from "../lib/telemetry";
import { Helmet, lineUpOf, Outline, useData } from "../ui/bits";
import { nameOfRace, placeOf } from "../lib/races";
import { RacePicker } from "../ui/RacePicker";
import { list, replaySay } from "../lib/say";
import { officialSay } from "../lib/official";
import { Official } from "../ui/Official";
import { PaceNote, Trust } from "../ui/Feature";
import { ReplayPanel } from "../ui/ReplayPanel";
import { Telemetry, type Entry } from "../ui/Telemetry";
import { useRace } from "../ui/useRace";
import { useWall } from "../ui/useWall";

type Drawn = { middle: number; nine: number };
/** Measured in three races. The others are drawn in the same way, so they get the range of these three. */
function drawnSay(id: string): string {
  const all = Object.values(drawn as Record<string, Drawn>), it = (drawn as Record<string, Drawn>)[id], range = (k: keyof Drawn) => { const v = all.map((x) => x[k]); return `${Math.min(...v)} to ${Math.max(...v)}`; };
  return it ? `In this race, half the time a car is drawn within ${it.middle} m of the place that its own speed gives, and nine times of ten within ${it.nine} m.`
    : `In the ${all.length === 3 ? "three" : all.length} races where we measured it, half the time a car was drawn within ${range("middle")} m of the place that its own speed gives, and nine times of ten within ${range("nine")} m.`;
}
const go = (id: string) => { location.hash = replayLink(id); };

export default function Replay({ race, query }: { race: string; query: URLSearchParams }) {
  // A link to a moment later in the race needs all of it at once.
  const { file, engine, whole } = useRace(race, query.has("lap") || query.has("t") ? null : 0);
  const circuit = useData<Circuit>(`circuits/${race}.json`);
  useEffect(() => { keep("race", race); }, [race]);
  if (file && engine && circuit) return <Race key={query.toString()} file={file} engine={engine} whole={whole} circuit={circuit} query={query} />;
  // The title and the circuit come first; the race itself is a larger file.
  return (
    <div className="in page">
      <div className="head"><h1 className="title">{nameOfRace(race) ?? "Race not found"}</h1><RacePicker chosen={race} choose={go} /></div>
      <div className="wait" role="status"><Outline id={race} />Loading the race</div>
    </div>
  );
}

function Race({ file, engine, whole, circuit, query }: { file: RaceFile; engine: Engine; whole: boolean; circuit: Circuit; query: URLSearchParams }) {
  const { motion } = useSettings();
  const begin = useMemo(() => {
    if (query.get("lap") === "end") return engine.end;
    const lap = Number(query.get("lap")), t = Number(query.get("t"));
    return Math.min(engine.end, lap > 1 ? engine.startOfLap(lap) : t > 0 ? t + BEHIND : 0);
  }, [engine, query]);
  const people = useMemo(() => lineUpOf({ year: file.year, teams: Object.fromEntries(file.drivers.map((d) => [d.code, d.team])), also: file.also }), [file]);
  const [snap, setSnap] = useState<Snapshot>(() => engine.at(begin));
  const [picked, setPicked] = useState(() => {
    const d = query.get("d") ?? recall("driver");
    return d && engine.codes.includes(d) ? d : engine.at(begin).cars[0].code;
  });
  const [rival, setRival] = useState<string | null>(query.get("vs"));
  const traces = useData<Traces>(whole ? `races/${file.id}-traces.json` : null);
  useEffect(() => { document.title = `${file.event} ${file.year} replay | Race Investigator`; }, [file]);
  const pick = useCallback((c: string) => { setPicked(c); keep("driver", c); }, []);
  // Best laps so far change only when a lap ends, so this list is worked out again only then.
  const laps = snap.cars.reduce((s, c) => s + c.lap, 0);
  const best = useMemo<Entry[]>(() => (traces ? engine.bestSoFar(traces, snap.clock) : []), [engine, traces, laps]); // eslint-disable-line react-hooks/exhaustive-deps
  const mine = best.find((b) => b.code === picked), others = best.filter((b) => b.code !== picked), other = others.find((b) => b.code === rival) ?? others[0];
  // Laps that were quicker by now but have too many missing readings to be compared.
  const hidden = [mine, other].flatMap((e) => (e && traces?.left_out[e.code] ? traces.left_out[e.code].filter((l) => l.end <= snap.clock - BEHIND && l.time < e.trace.time).slice(-1).map((l) => ({ code: e.code, lap: l.lap })) : []));
  const compare = query.has("vs") && !!mine && !!other;
  useEffect(() => {
    if (compare) document.getElementById("telemetry")?.scrollIntoView({ behavior: motion ? "smooth" : "instant", block: "start" });
  }, [compare, motion]);
  const short = placeOf(file.event), last = (c: string) => personOf(file.year, c).last;
  const gone = [[file.out_on_lap_1, "stopped on the first lap"], [file.did_not_start, "did not start"]].map(([who, did]) => (who?.length ? ` ${list((who as string[]).map(last))} ${did}.` : "")).join("");
  return (
    <>
      <div className="in page">
        <div className="head">
          <div>
            <h1 className="title">{short} {file.year}</h1>
            <p className="lead">{day(file.date)}. {file.why}. Pick a driver to follow.{gone}</p>
          </div>
          <RacePicker chosen={file.id} choose={go} />
        </div>
        <ReplayPanel file={file} circuit={circuit} engine={engine} whole={whole} begin={begin} picked={picked} pick={pick} onSnap={setSnap} />
        <p className="lead said">{replaySay(snap, picked, last, file.total_laps)}{snap.over && ` ${officialSay(file.id, picked, last) ?? ""}`}</p>
        {snap.over && <Official race={file.id} people={people} last={last} picked={picked} pick={pick} />}
      </div>
      <div className="strip" style={{ marginTop: "clamp(40px, 5vw, 72px)" }}>
        <div className="in">
          <div><b>{(circuit.length / 1000).toFixed(3)} km</b><span>One lap</span></div>
          <div><b>{circuit.corners.length}</b><span>Corners</span></div>
          <div><b>{file.total_laps}</b><span>Laps planned</span></div>
          <div><b>{snap.fastest ? lapTime(snap.fastest.time) : "–"}</b><span>{snap.fastest ? `${last(snap.fastest.code)}, fastest lap so far` : "Fastest lap so far"}</span>{snap.fastest && <Helmet who={people.get(snap.fastest.code)!} number />}</div>
        </div>
      </div>
      {traces && mine && other ? (
        <>
          <Telemetry year={file.year} circuit={circuit} traces={traces} people={people} one={mine} two={other} title={`${last(picked)} against ${last(other.code)}`}
            lead="Their best laps up to this point of the race. Zoom into some corners, or move along the lap.">
            <label className="versus">Compare with
              <select value={other.code} onChange={(e) => setRival(e.target.value)}>{others.map((o) => <option key={o.code} value={o.code}>{last(o.code)}, {lapTime(o.trace.time)}</option>)}</select>
            </label>
            {snap.over ? <PaceNote race={file.id} year={file.year} a={mine.code} b={other.code} gap={other.trace.time - mine.trace.time} /> : <p className="cap pace-note">Their true race pace appears here when the race has ended, because it uses the whole race.</p>}
            {hidden.map((h) => <p key={h.code} className="cap">{last(h.code)} was quicker on lap {h.lap}, but that lap has too many missing speed readings to be compared.</p>)}
          </Telemetry>
          <Stand circuit={circuit} entry={mine} name={last(picked)} />
        </>
      ) : (
        <section className="block tel"><div className="in"><h2>Two laps compared</h2><p className="lead">{traces ? "No timed lap yet. Play the race on, and the best laps so far will appear here." : "Loading the laps"}</p></div></section>
      )}
      <Suspense fallback={null}><Trust id="replay" race={file.id} notes={<Notes id={file.id as keyof typeof accuracy} />} /></Suspense>
    </>
  );
}

/** The chosen driver's best lap so far, standing up as a wall. */
function Stand({ circuit, entry, name }: { circuit: Circuit; entry: Entry; name: string }) {
  const lap = useMemo(() => ({ points: circuit.points, corners: circuit.corners, speed: speedOf(entry.trace), length: circuit.length, time: entry.trace.time }), [circuit, entry.trace]);
  const { slider, speed, place, open, toggle } = useWall(lap, circuit.corners);
  return (
    <section className={open ? "stand open" : "stand"}>
      <canvas {...slider} aria-label={`${name}'s best lap so far in 3D. The wall is higher where the car is faster. Use the arrow keys to move along the lap.`} />
      <div className="over">
        <div className="in">
          <h2>{name}'s lap, as high as it is fast</h2>
          <div className="cta"><button className="b" onClick={toggle}>{open ? "Roll it back up" : "Unroll the lap"}</button></div>
        </div>
        <div className="live"><b ref={speed} /><span ref={place} /></div>
      </div>
    </section>
  );
}

function Notes({ id }: { id: keyof typeof accuracy }) {
  return (
    <>
        <details>
          <summary>What the words mean</summary>
          <div><dl>
            <dt>Gap</dt><dd>How many seconds a car is behind: the time since the car ahead passed the same place.</dd>
            <dt>Tyres</dt><dd>S, M and H are soft, medium and hard. Soft tyres are quick but wear fast, hard tyres last longest. I is intermediate, for a damp track, and W is wet, for heavy rain. The number beside them is how many laps they have done.</dd>
            <dt>Yellow flag</dt><dd>Danger on part of the track. No overtaking there.</dd>
            <dt>Safety car</dt><dd>A car that slows the field after an accident, so the gaps shrink. A virtual safety car makes everyone slow down without one, so the gaps stay the same.</dd>
            <dt>Red flag</dt><dd>The race is stopped, and the cars wait in the pit lane.</dd>
            <dt>Race control and stewards</dt><dd>Race control runs the race and notes incidents. The stewards then decide whether an incident needs a penalty.</dd>
          </dl></div>
        </details>
        <details>
          <summary>How this is worked out</summary>
          <div>
            <p>The outline is the average line the cars drove that weekend. It is a little shorter than the official lap length, which is measured along the middle of the track.</p>
            <p>Order, gaps and lap ends come from the checked timing data. Only the drawing of the cars is smoothed, by one to two metres on average, because their positions arrive unevenly. {drawnSay(id)}</p>
            <p>Everything here comes from data up to the replay clock, so nothing later is given away. The race is shown two seconds behind it. Penalties given after the race are not in the order.</p>
            <p>A car's data ends with its last finished lap. If it stops during the next one, the list says "No data", then "Out". In the pit lane, a car is drawn beside the nearest part of the track.</p>
            <p>The time between two laps is exact at the end of each official sector. In between, it is typically {accuracy[id]} seconds off in this race.</p>
          </div>
        </details>
    </>
  );
}
