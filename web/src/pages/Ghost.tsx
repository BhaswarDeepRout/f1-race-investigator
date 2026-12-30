import { placeOf } from "../lib/races";
import { useEffect, useMemo, useRef, useState } from "react";
import { fade, pairColors } from "../lib/color";
import type { BestLaps, GhostLap, Ghosts, HomeRace } from "../lib/data";
import { lapTime, TYRES } from "../lib/format";
import { lapOf, leadAt, lostBy, placeAt } from "../lib/ghost";
import { personOf, teamOf } from "../lib/grid";
import { keep, recall, useSettings } from "../lib/settings";
import drawn from "../lib/drawn.json";
import { ghostSay, secs, SURE } from "../lib/say";
import { read, Surface, type } from "../lib/surface";
import { Helmet, lineUp, useData } from "../ui/bits";
import { Feature, Loading, PaceNote, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

type Pick = { code: string; year: number; team: string; second: boolean; trace: GhostLap; sectors: [number, number] };
/** Each driver's best lap that can be compared, quickest first. */
const picks = (b: BestLaps, people: ReturnType<typeof lineUp>): Pick[] => Object.entries(b.laps).map(([code, trace]) => ({ code, year: b.year, team: trace.team, second: people.get(code)!.second, trace, sectors: b.sectors })).sort((x, y) => x.trace.time - y.trace.time);
const NONE = new Set<string>(), SPEEDS = [1, 2, 5];
const place = (r: HomeRace) => placeOf(r.event);

const TITLE = "Race against a ghost";
/** How far off the time in the middle of a lap was. Tested in three races only. */
function offBy(race: string): string {
  const all = drawn as Record<string, { ghost: number }>, v = Object.values(all).map((x) => x.ghost);
  return all[race] ? `${all[race].ghost.toFixed(2)} s off in a test in this race` : `${Math.min(...v).toFixed(2)} to ${Math.max(...v).toFixed(2)} s off in a test in three other races`;
}
export default function Ghost({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), id = shown?.race.id;
  const data = useData<Ghosts>(id ? `ghosts/${id}.json` : null);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Ghosts; query: URLSearchParams }) {
  const other = data.then, { motion } = useSettings(), then = useMemo(() => (other ? lineUp(other.year, Object.fromEntries(Object.entries(other.laps).map(([c, l]) => [c, l.team]))) : new Map() as typeof people), [other]);
  const mine = useMemo(() => picks(data.now, people), [data, people]), theirs = useMemo(() => (other ? picks(other, then) : []), [other, then]);
  const [me, setMe] = useState(() => { const d = query.get("d") ?? recall("driver"); return mine.some((x) => x.code === d) ? d! : mine[0].code; });
  useShows([me], mine.map((x) => x.code));
  const [it, setIt] = useState(() => query.get("vs") ?? `now ${mine.find((x) => x.code !== me)!.code}`);
  const you = mine.find((x) => x.code === me)!, ghost = (it.startsWith("then ") ? theirs : mine).find((x) => x.code === it.split(" ")[1]) ?? mine[0];
  const laps = useMemo(() => ({ you: lapOf(you.trace, you.sectors), ghost: lapOf(ghost.trace, ghost.sectors) }), [you, ghost]), lost = useMemo(() => lostBy(laps.you, laps.ghost), [laps]);
  const colors = pairColors(teamOf(you.year, you.team).main, teamOf(ghost.year, ghost.team).main), last = (p: Pick) => personOf(p.year, p.code).last;
  const named = (p: Pick) => (p.year === race.year ? last(p) : `${last(p)} of ${p.year}`);
  const same = you.code === ghost.code && you.year === ghost.year;

  const clock = useRef(0), [playing, play] = useState(false), [speed, setSpeed] = useState(2), [shown, show] = useState(0);
  const strip = useRef<HTMLCanvasElement>(null), surface = useRef<Surface | null>(null), lead = useRef<HTMLElement>(null), words = useRef<HTMLSpanElement>(null);
  const empty = useMemo(() => [], []), { canvas, view } = useTrack(circuit, empty, NONE), end = Math.max(laps.you.time, laps.ghost.time);

  // Who is ahead around the lap, drawn once faint and once bright. While the cars run, only the edge between the two moves.
  const strips = useRef<{ key: string; faint: HTMLCanvasElement; bright: HTMLCanvasElement } | null>(null);
  const lay = (s: Surface) => {
    const { w, h, q } = s, key = [w, h, q].join();
    if (strips.current?.key === key) return strips.current;
    const high = Math.max(...lost), deep = Math.min(...lost), top = Math.max(0.05, high), low = Math.min(-0.05, deep), Y = (v: number) => 24 + ((top - v) / (top - low)) * (h - 48);
    const [faint, bright] = [0.28, 0.85].map((alpha) => {
      const e = document.createElement("canvas"), c = e.getContext("2d")!;
      e.width = s.canvas.width;
      e.height = s.canvas.height;
      c.scale(q, q);
      for (let x = 0; x < w; x += 2) {
        const v = read(lost, x / w), y = Y(v);
        c.fillStyle = fade(v > 0 ? colors.a : colors.b, alpha);
        c.fillRect(x, Math.min(y, Y(0)), 2, Math.max(1, Math.abs(y - Y(0))));
      }
      c.strokeStyle = "#a3a1a6";
      c.beginPath();
      c.moveTo(0, Math.round(Y(0)) + 0.5);
      c.lineTo(w, Math.round(Y(0)) + 0.5);
      c.stroke();
      type(c, 13, 650);
      c.fillStyle = "#c4c1c6";
      c.fillText(`${last(you)} ahead`, 0, 12);
      c.fillText(`Ghost of ${last(ghost)} ahead`, 0, h - 3);
      c.textAlign = "right";
      if (high > 0.05) c.fillText(`+${high.toFixed(2)} s`, w, 12);
      if (deep < -0.05) c.fillText(secs(deep), w, h - 3);
      return e;
    });
    return (strips.current = { key, faint, bright });
  };
  // Both drawings and the big number follow one clock.
  const draw = useMemo(() => () => {
    const s = surface.current, t = clock.current, now = leadAt(laps.you, laps.ghost, t);
    if (lead.current) lead.current.textContent = secs(now);
    if (words.current) words.current.textContent = Math.abs(now) < 0.005 ? "level" : `${now > 0 ? last(you) : `the ghost of ${last(ghost)}`} ahead`;
    view.current?.paint();
    if (!s?.w) return;
    const { c, w, h, q, canvas: e } = s, { faint, bright } = lay(s), at = Math.min(placeAt(laps.you, t), placeAt(laps.ghost, t)), edge = Math.round(at * w * q);
    c.setTransform(1, 0, 0, 1, 0, 0);
    c.clearRect(0, 0, e.width, e.height);
    c.drawImage(faint, 0, 0);
    if (edge > 0) {
      c.clearRect(0, 0, edge, e.height);
      c.drawImage(bright, 0, 0, edge, e.height, 0, 0, edge, e.height);
    }
    s.reset();
    c.fillStyle = "#fff";
    c.fillRect(at * w - 1.5, 6, 3, h - 12);
  }, [laps, lost, colors.a, colors.b, you, ghost]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    strips.current = null;
    const s: Surface = new Surface(strip.current!, () => draw());
    // The words on the strip need the typeface, which may arrive later than the first drawing.
    document.fonts?.ready.then(() => { strips.current = null; if (surface.current === s) draw(); });
    surface.current = s;
    return () => { s.destroy(); surface.current = null; };
  }, [draw]);
  useEffect(() => {
    if (!view.current) return;
    view.current.runners = () => [
      { code: you.code, team: teamOf(you.year, you.team), second: you.second, ghost: false, at: placeAt(laps.you, clock.current) },
      { code: ghost.year === race.year ? ghost.code : `${ghost.code} ${ghost.year}`, team: teamOf(ghost.year, ghost.team), second: ghost.second, ghost: true, at: placeAt(laps.ghost, clock.current) },
    ];
    draw();
  }, [view, draw, laps, you, ghost, race]);
  const seek = (t: number) => { clock.current = Math.min(end, Math.max(0, t)); show(clock.current); draw(); };
  // Another pair starts again from the line.
  useEffect(() => { play(false); clock.current = 0; show(0); draw(); }, [laps]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const v = view.current;
    if (!v || !playing) return;
    if (!motion) {
      const id = setInterval(() => { seek(clock.current + speed); if (clock.current >= end) play(false); }, 1000);
      return () => clearInterval(id);
    }
    let told = 0;
    v.step = (ms) => {
      clock.current = Math.min(end, clock.current + (ms / 1000) * speed);
      told += ms;
      if (told > 200) { told = 0; show(clock.current); }
      draw();
      if (clock.current < end) return true;
      show(end);
      play(false);
      return false;
    };
    v.run();
    return () => { v.step = null; };
  }, [playing, speed, motion, laps, draw]); // eslint-disable-line react-hooks/exhaustive-deps

  const start = () => {
    if (clock.current >= end) seek(0);
    // The track comes into view first, on small screens above all.
    if (!playing) canvas.current?.parentElement?.scrollIntoView({ behavior: motion ? "smooth" : "instant", block: "nearest" });
    play(!playing);
  };
  const gone = you.trace.quicker;
  const card = (p: Pick, turned: boolean, color: string, note: string | null) => (
    <div className="duo">
      <Helmet who={(p.year === race.year ? people : then).get(p.code)!} number={!turned} turned={turned} />
      <div>
        <span className="key"><i style={{ background: color }} />{named(p)}{note && <small>shown in {note}</small>}</span>
        <b>{lapTime(p.trace.time)}</b> <small>lap {p.trace.lap}</small>
      </div>
    </div>
  );
  const row = (name: string, f: (p: Pick) => string) => <tr><th scope="row">{name}</th><td>{f(you)}</td><td>{f(ghost)}</td></tr>;
  return (
    <Feature id="ghost" race={race.id} title={TITLE} say={same ? "Choose another lap as the ghost: this one is the same lap." : ghostSay(last(you), named(ghost), lost)}
      facts={[
        { value: lapTime(you.trace.time), label: `${last(you)}, lap ${you.trace.lap}` },
        { value: lapTime(ghost.trace.time), label: `${named(ghost)}, lap ${ghost.trace.lap}` },
        { value: `${Math.round(you.trace.track)} °C`, label: `Track, ${you.trace.rain ? "rain" : "no rain"}` },
        { value: `${Math.round(ghost.trace.track)} °C`, label: `Track for the ghost, ${ghost.trace.rain ? "rain" : "no rain"}` },
      ]}
      notes={<details open>
        <summary>What was different</summary>
        <div>
          <table>
            <thead><tr><th scope="col" /><th scope="col">{named(you)}</th><th scope="col">{named(ghost)}</th></tr></thead>
            <tbody>
              {row("Tyres", (p) => `${TYRES[p.trace.tyre]}${p.trace.age === null ? "" : `, ${p.trace.age} ${p.trace.age === 1 ? "lap" : "laps"} old`}`)}
              {row("Track and air", (p) => `${Math.round(p.trace.track)} °C and ${Math.round(p.trace.air)} °C`)}
              {row("Weather", (p) => (p.trace.rain ? "Rain" : "No rain"))}
              {row("Fuel", (p) => `Not published. The car had done ${p.trace.lap - 1} laps`)}
              {row("Car rules", (p) => `${p.year}, the rules ${p.year > 2025 ? "that began in 2026" : "of 2022 to 2025"}`)}
            </tbody>
          </table>
          <p>Both laps are each driver's best race lap that can be compared. The time is exact at the end of each official sector. In between it comes from the cars' own speed, and was typically {offBy(race.id)}. So a lead of less than {SURE} s in the middle of the lap is called level here. {ghost.year !== race.year ? `The circuit had the same layout in ${ghost.year}, but the cars were a year ${ghost.year < race.year ? "older" : "newer"}.` : ""}</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="who">
          {card(you, false, colors.a, null)}{card(ghost, true, colors.b, colors.name)}
          <div className="choose">
            <label className="versus">Lap<select value={me} onChange={(e) => { setMe(e.target.value); keep("driver", e.target.value); }}>{mine.map((x) => <option key={x.code} value={x.code}>{last(x)}, {lapTime(x.trace.time)}</option>)}</select></label>
            <label className="versus">Ghost<select value={it} onChange={(e) => setIt(e.target.value)}>
              <optgroup label={`${place(race)} ${race.year}`}>{mine.map((x) => <option key={x.code} value={`now ${x.code}`}>{last(x)}, {lapTime(x.trace.time)}</option>)}</optgroup>
              {other && <optgroup label={`${place(race)} ${other.year}`}>{theirs.map((x) => <option key={x.code} value={`then ${x.code}`}>{last(x)}, {lapTime(x.trace.time)}</option>)}</optgroup>}
            </select></label>
          </div>
        </div>
        {ghost.year === race.year && !same && <PaceNote race={race.id} year={race.year} a={you.code} b={ghost.code} gap={ghost.trace.time - you.trace.time} />}
        {gone && <p className="cap">{last(you)} was quicker on lap {gone.lap} ({lapTime(gone.time)}), but that lap has too many missing speed readings to be compared.</p>}
        <div className="field">
          <canvas ref={canvas} className="plan" role="img" aria-label={`The ${race.event} circuit as raced in ${circuit.year}, with both cars on the lap`} />
          <div className="live"><b ref={lead} /><span ref={words} /></div>
        </div>
        <div className="bar">
          <button className="b" onClick={start}>{playing ? "Pause" : shown >= end ? "Again" : "Start both"}</button>
          <div className="line">
            <div className="rail"><i className="done" style={{ transform: `scaleX(${shown / end})` }} /><i className="hand" style={{ left: `${(shown / end) * 100}%` }} /></div>
            <input type="range" min={0} max={end} step={0.1} value={shown} aria-label="Moment of the lap" aria-valuetext={`${shown.toFixed(1)} seconds into the lap`} onChange={(e) => seek(Number(e.target.value))} />
          </div>
          <div className="sp" role="group" aria-label="Speed">{SPEEDS.map((s) => <button key={s} aria-pressed={s === speed} onClick={() => setSpeed(s)}>{s}×</button>)}</div>
        </div>
        <canvas ref={strip} className="lead-strip" role="img" aria-label={`Who is ahead around the lap. ${ghostSay(last(you), named(ghost), lost)}`} />
      </div>
    </Feature>
  );
}
