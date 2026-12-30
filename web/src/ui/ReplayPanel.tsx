import { memo, useCallback, useEffect, useMemo, useRef, useState, type KeyboardEvent } from "react";
import type { Circuit, RaceFile } from "../lib/data";
import { clock as hms, lapTime, sentence, TYRES } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { MapView } from "../lib/mapview";
import { BEHIND, Replay as Engine, type Car, type Snapshot } from "../lib/replay";
import { useSettings } from "../lib/settings";
import { Helmet, lineUpOf, Plate, Roll, Tyre } from "./bits";

const SPEEDS = [1, 10, 30, 60];
/** The order is always as high as the map: with more cars the lines are a little lower. */
const HIGH = 612, rowOf = (cars: number) => Math.min(34, HIGH / cars);
const FLAGS: Record<string, string> = { yellow: "Yellow flag", "safety car": "Safety car", "virtual safety car": "Virtual safety car", "red flag": "Red flag: the race is stopped" };

type Props = {
  file: RaceFile; circuit: Circuit; engine: Engine; begin: number; picked: string; pick: (code: string) => void;
  /** False while only the first minutes have arrived. */
  whole?: boolean;
  /** Start by itself as soon as it can be seen. */
  auto?: boolean;
  /** Told about the clock at most four times a second. */
  onSnap?: (s: Snapshot) => void;
};

/** The race: live order, the map with every car, race control and the timeline. */
export function ReplayPanel({ file, circuit, engine, begin, picked, pick, auto = false, whole = true, onSnap }: Props) {
  const { motion } = useSettings();
  const clock = useRef(begin);
  const [snap, setSnap] = useState(() => engine.at(begin));
  const [playing, setPlaying] = useState(auto && motion);
  const [speed, setSpeed] = useState(10);
  const [lights, setLights] = useState<number | null>(null);
  const [ahead, setAhead] = useState(false);
  const canvas = useRef<HTMLCanvasElement>(null);
  const map = useRef<MapView | null>(null);
  const latest = useRef(snap);
  const people = useMemo(() => lineUpOf({ year: file.year, teams: Object.fromEntries(file.drivers.map((d) => [d.code, d.team])), also: file.also }), [file]);

  // A moment that has not arrived yet is shown as soon as the rest of the race is there.
  const wanted = useRef<number | null>(null), [waits, wait] = useState(false);
  const show = useCallback((t: number) => {
    const late = t > engine.ready;
    wanted.current = late ? t : null;
    wait(late);
    if (late) return;
    clock.current = Math.min(engine.end, Math.max(0, t));
    const s = engine.at(clock.current);
    latest.current = s;
    if (map.current) {
      map.current.status = s.status;
      map.current.paint();
    }
    setSnap(s);
    onSnap?.(s);
  }, [engine, onSnap]);

  useEffect(() => {
    const m = new MapView(canvas.current!, circuit.points, circuit.corners, file.drivers.map((d) => ({ code: d.code, team: teamOf(file.year, d.team), second: people.get(d.code)!.second })));
    m.shown = () => latest.current.cars.filter((c) => c.state !== "out").map((c) => ({ code: c.code, laps: engine.drawn(c.code, clock.current), dim: c.state === "pit" || c.state === "no data" }));
    map.current = m;
    (window as unknown as { __map?: MapView }).__map = m;
    show(clock.current);
    return () => m.destroy();
  }, [circuit, engine, file, people, show]);
  useEffect(() => { if (whole && wanted.current !== null) show(wanted.current); }, [whole, show]);
  useEffect(() => {
    if (!map.current) return;
    map.current.picked = picked;
    map.current.paint();
  }, [picked]);

  // The words on the map keep their place, so labels are told where they are.
  const words = `${snap.lap} ${snap.rain} ${snap.trackTemp} ${snap.status} ${snap.over} ${snap.clock > BEHIND} ${picked}`;
  useEffect(() => {
    const box = canvas.current!.parentElement!, measure = () => {
      if (!map.current || !canvas.current) return;  // the page may be gone before the last call
      const o = canvas.current.getBoundingClientRect();
      map.current.keep = [...box.querySelectorAll(".now .lap, .now .wx, .flag, .big")].map((e) => e.getBoundingClientRect()).filter((r) => r.width)
        .map((r) => ({ x0: r.left - o.left - 4, y0: r.top - o.top - 4, x1: r.right - o.left + 4, y1: r.bottom - o.top + 4 }));
      map.current.paint();
    };
    measure();
    const watch = new ResizeObserver(measure);
    for (const e of [box, ...box.querySelectorAll(".now, .big")]) watch.observe(e);
    return () => watch.disconnect();
  }, [words, circuit, engine]);

  // With motion on, the map moves every frame and the lists follow four times a second. With motion off, everything moves in steps of one second.
  useEffect(() => {
    const m = map.current;
    if (!m || !playing) return;
    if (!motion) {
      const id = setInterval(() => {
        show(clock.current + speed);
        if (clock.current >= engine.end) setPlaying(false);
      }, 1000);
      return () => clearInterval(id);
    }
    let told = 0;
    m.step = (ms) => {
      clock.current = Math.min(engine.ready, clock.current + (ms / 1000) * speed);
      told += ms;
      if (told >= 250) {
        told = 0;
        show(clock.current);
      }
      if (clock.current < engine.end) return true;  // or the rest of the race is still on its way
      show(engine.end);
      setPlaying(false);
      return false;
    };
    m.run();
    return () => { m.step = null; };
  }, [playing, speed, motion, engine, show]);

  // Five start lights, only when a race is started from the grid.
  const away = useCallback(() => {
    setLights(null);
    clock.current = Math.max(clock.current, BEHIND);
    setPlaying(true);
  }, []);
  useEffect(() => {
    if (lights === null) return;
    const id = setTimeout(() => (lights >= 6 ? away() : setLights(lights + 1)), lights === 5 ? 420 : 240);
    return () => clearTimeout(id);
  }, [lights, away]);
  const toggle = useCallback(() => {
    if (lights !== null) return away();
    if (playing) return setPlaying(false);
    if (clock.current >= engine.end) show(0);
    if (clock.current === 0 && motion) setLights(0);
    else setPlaying(true);
  }, [away, engine, lights, motion, playing, show]);

  const keys = (e: KeyboardEvent) => {
    const at = (e.target as HTMLElement).closest("button, input, select, a, summary");
    if (e.key === " " && !at) {
      e.preventDefault();
      toggle();
    } else if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && at?.tagName !== "SELECT") {
      e.preventDefault();
      show(clock.current + (e.key === "ArrowRight" ? 10 : -10));
    }
  };
  const seek = (t: number) => show(t >= engine.end - BEHIND ? engine.end : t + BEHIND);

  const now = Math.max(0, snap.clock - BEHIND), total = engine.end - BEHIND, me = snap.cars.find((c) => c.code === picked)!, driver = personOf(file.year, picked), team = people.get(picked)!.team;
  const flag = snap.over ? undefined : FLAGS[snap.status], red = snap.status === "red flag" && !snap.over;
  const quickest = snap.fastest?.code === picked;
  return (
    <div className={playing ? "moves" : undefined} onKeyDown={keys} role="group" aria-label={`Replay of ${file.event} ${file.year}`}>
      <div className="rep" style={{ "--high": `${HIGH}px`, "--row": `${rowOf(file.drivers.length)}px` } as React.CSSProperties}>
        <Order snap={snap} people={people} year={file.year} picked={picked} pick={pick} ahead={ahead} />
        <div className={red ? "map stop" : "map"} tabIndex={0} aria-label="Map. Press space to play or pause, and the arrow keys to move ten seconds.">
          <canvas ref={canvas} role="img" aria-label={`The ${circuit.event} circuit as raced in ${circuit.year}, with every car on it`} />
          <div className="now">
            <p className="lap"><span className="hide">Lap </span><Roll value={snap.lap} /><small> / {file.total_laps}</small></p>
            <p className="wx">{snap.rain ? "Rain" : "No rain"}{snap.trackTemp !== null ? `, track ${Math.round(snap.trackTemp)} °C` : ""}</p>
          </div>
          <p className={red ? "flag stopped" : flag ? "flag caution" : "flag"} aria-live="polite">{waits ? "Loading the race" : snap.over ? "Finished" : flag ?? (now > 0 ? "Track clear" : "On the grid")}</p>
          <div className="big">
            <Helmet who={people.get(picked)!} number />
            <div>
              <h3>{driver.name}</h3>
              <div className="tm"><Plate year={file.year} team={team} />{team}</div>
              <p>P{me.order}, last lap {me.last === null ? "none yet" : lapTime(me.last)}</p>
              <p className={quickest ? "quickest" : "quiet"}>{me.best === null ? `${TYRES[me.tyre]} tyres` : quickest ? `${lapTime(me.best)}, fastest lap so far` : `Best ${lapTime(me.best)}, ${me.stops} ${me.stops === 1 ? "stop" : "stops"}`}</p>
            </div>
          </div>
          {lights !== null && (
            <button className="lights" onClick={away} aria-label="Skip the start lights"><span>{[1, 2, 3, 4, 5].map((n) => <i key={n} className={lights >= n && lights < 6 ? "on" : ""} />)}</span></button>
          )}
        </div>
        <div className="feed">
          <h3>Race control</h3>
          <Feed messages={snap.messages} count={snap.messages.length} />
        </div>
      </div>
      <div className="bar">
        <button className="b" onClick={toggle}>{playing || lights !== null ? "Pause" : snap.over ? "Play again" : "Play"}</button>
        <div className="line">
          <div className="rail">
            <i className="done" style={{ transform: `scaleX(${now / total})` }} />
            {engine.flagsSoFar(snap.clock).map((b) => <i key={b.from} className={b.status === "red flag" ? "band red" : "band"} title={FLAGS[b.status]} style={{ left: `${(100 * b.from) / total}%`, width: `max(2px, ${(100 * (b.to - b.from)) / total}%)` }} />)}
            <i className="hand" style={{ left: `${(100 * now) / total}%` }} />
          </div>
          <input type="range" min={0} max={Math.ceil(total)} step={1} value={Math.round(now)} aria-label="Time in the race" aria-valuetext={`Lap ${snap.lap} of ${file.total_laps}, ${hms(now)}`}
            onChange={(e) => seek(Number(e.target.value))} />
        </div>
        <button className="swap" onClick={() => setAhead(!ahead)}>{ahead ? "Gap to car ahead" : "Gap to leader"}</button>
        <div className="sp" role="group" aria-label="Speed">{SPEEDS.map((s) => <button key={s} aria-pressed={s === speed} onClick={() => setSpeed(s)}>{s}×</button>)}</div>
      </div>
    </div>
  );
}

function gapText(c: Car, ahead: boolean): string {
  if (c.state === "out") return "Out";
  if (c.state === "no data") return "No data";
  if (c.state === "pit") return "In pit";
  if (c.order === 1) return "Leader";
  const g = ahead ? c.toAhead : c.toLeader;
  if (g !== null) return `+${g.toFixed(1)}`;
  return !ahead && c.lapsDown ? `+${c.lapsDown} lap${c.lapsDown > 1 ? "s" : ""}` : "–";
}

type People = ReturnType<typeof lineUpOf>;
function Order({ snap, people, year, picked, pick, ahead }: { snap: Snapshot; people: People; year: number; picked: string; pick: (c: string) => void; ahead: boolean }) {
  const cars = useMemo(() => [...snap.cars].sort((a, b) => a.code.localeCompare(b.code)), [snap]);
  return (
    <ol className="tower" aria-label="Order">
      <li aria-hidden style={{ position: "static", height: cars.length * rowOf(cars.length), visibility: "hidden" }} />
      {cars.map((c) => (
        <Row key={c.code} code={c.code} order={c.order} of={cars.length} tyre={c.tyre} age={c.age} gap={gapText(c, ahead)} away={c.state === "out" || c.state === "no data"} on={c.code === picked} who={people.get(c.code)!} name={personOf(year, c.code).name} pick={pick} />
      ))}
    </ol>
  );
}
/** One line of the order. It is drawn again only when something in it is different. */
const Row = memo(function Row(p: { code: string; order: number; of: number; tyre: string; age: number | null; gap: string; away: boolean; on: boolean; who: Parameters<typeof Helmet>[0]["who"]; name: string; pick: (c: string) => void }) {
  return (
    <li aria-posinset={p.order} aria-setsize={p.of} style={{ transform: `translateY(${(p.order - 1) * rowOf(p.of)}px)` }}>
      <button className={p.away ? "row away" : "row"} aria-pressed={p.on} onClick={() => p.pick(p.code)} aria-label={`${p.order}, ${p.name}, ${p.gap}, ${TYRES[p.tyre]} tyres${p.age ? `, ${p.age} ${p.age === 1 ? "lap" : "laps"} old` : ""}`}>
        <span className="n">{p.order}</span><Helmet who={p.who} /><b>{p.code}</b>{p.away ? <span /> : <Tyre kind={p.tyre} />}<span className="age">{p.away ? "" : p.age}</span><span className="gap">{p.gap}</span>
      </button>
    </li>
  );
});

const Feed = memo(
  function Feed({ messages }: { messages: Snapshot["messages"]; count: number }) {
    if (!messages.length) return <p className="quiet" style={{ fontSize: 14 }}>Nothing yet. Messages appear at the moment they were sent.</p>;
    return (
      <ol tabIndex={0} aria-label="Messages, newest first">
        {messages.slice(-40).toReversed().map((m) => <li key={`${m.at}${m.text}`} className={m.kind === "penalty" ? "sanction" : undefined}><time>{hms(m.at)}</time>{sentence(m.text.replace(/^FIA STEWARDS: /, ""))}</li>)}
      </ol>
    );
  },
  (a, b) => a.count === b.count,
);
