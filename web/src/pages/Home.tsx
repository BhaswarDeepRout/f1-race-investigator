import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { drawCar } from "../lib/art";
import type { Calendar, Circuit, HomeRace, RaceFile, Traces } from "../lib/data";
import { day, lapTime } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { Replay as Engine, BEHIND } from "../lib/replay";
import features from "../lib/features.json";
import { count } from "../lib/groups";
import { featureLink, replayLink } from "../lib/route";
import { keep, recall } from "../lib/settings";
import { read, Surface, type } from "../lib/surface";
import { Track } from "../lib/track";
import { daysUntil, nextWeekend } from "../lib/weekend";
import { Helmet, lineUpOf, Plate, useData } from "../ui/bits";
import { placeOf as place, raceOf, raceOfDay } from "../lib/races";
import { RacePicker } from "../ui/RacePicker";
import { PaceNote } from "../ui/Feature";
import { ReplayPanel } from "../ui/ReplayPanel";
import { Telemetry } from "../ui/Telemetry";
import { useWall } from "../ui/useWall";

const ordinal = (n: number) => `${n}${n % 100 > 10 && n % 100 < 14 ? "th" : (["th", "st", "nd", "rd"][n % 10] ?? "th")}`;
type People = ReturnType<typeof lineUpOf>;

export default function Home() {
  const calendar = useData<Calendar>("calendar.json");
  const [chosen, choose] = useState(() => raceOf(recall("race"))?.id ?? raceOfDay()), [first] = useState(chosen);
  const race = useData<HomeRace>(`home/${chosen}.json`);
  useEffect(() => { document.title = "Race Investigator"; }, []);
  const pick = (id: string) => { choose(id); keep("race", id); };
  return (
    <>
      <Hero calendar={calendar} race={chosen} first={first} />
      {race ? (
        <>
          <RaceSection key={race.id} race={race} picker={<RacePicker chosen={race.id} choose={pick} />} />
          <Four key={`four-${race.id}`} race={race} />
          <section className="in block sum"><h2>{count("failed")} of 35 failed their check</h2><p className="lead">{count("passed")} passed. Every result is on one page, with its numbers and its limits.</p><a className="b" href="#/how-well">How well does it work?</a></section>
        </>
      ) : <div className="wait">Loading races</div>}
    </>
  );
}

function Hero({ calendar, race, first }: { calendar: Calendar | null; race: string; first: string }) {
  const today = useMemo(() => new Date(), []);
  const next = calendar && nextWeekend(calendar, today);
  // A new circuit has no outline yet, and after the last race there is no next one: then show the race that the page opened with.
  const known = !!next?.circuit, id = calendar ? (next?.circuit ?? first) : null;
  const circuit = useData<Circuit>(id && `circuits/${id}.json`);
  const lap = useMemo(() => circuit && { points: circuit.points, corners: circuit.corners, speed: circuit.lap.speed, length: circuit.length, time: circuit.lap.time }, [circuit]);
  const { slider, speed, place: where, open, toggle } = useWall(lap, circuit?.corners ?? []);
  const days = next ? daysUntil(next.date, today) : 0, name = !calendar ? "" : place(known ? next!.name : raceOf(first)!.event), year = Number(id?.slice(0, 4));
  const best = circuit?.lap, driver = circuit && personOf(circuit.year, circuit.lap.driver);
  return (
    <>
      <header className={open ? "hero open" : "hero"}>
        <canvas {...slider} aria-label={circuit ? `${name} circuit in 3D, as raced in ${circuit.year}. The wall is higher where the car is faster. Use the arrow keys to move along the lap.` : "Circuit loading"} />
        <div className="in">
          {calendar && (
            <>
              <p className="d below">{known ? (days <= 2 ? "This weekend" : `Next race, round ${next!.round}`) : `Round ${raceOf(first)?.round} of ${raceOf(first)?.year}`}</p>
              <h1 className={name.length > 9 ? "long" : undefined}>{name}</h1>
              <p className="d below">{known ? `${day(next!.date)}, ${days === 0 ? "today" : days === 1 ? "tomorrow" : `${days} days to go`}` : `${year} race`}</p>
              <div className="cta">
                <button className="b" onClick={toggle}>{open ? "Roll it back up" : "Unroll the lap"}</button>
                <a className="b dark" href={replayLink(race)}>Watch a replay</a>
              </div>
              <p className="note below">The wall is as high as the car is fast. Drag to turn it. Layout as raced in {year}.{circuit?.own && " Our source has no corner numbers for this circuit, so the corners have our own letters."}{next && !known ? ` ${next.name} is next, on a circuit without race data yet.` : ""}</p>
            </>
          )}
        </div>
        <div className="live"><b ref={speed} /><span ref={where} /></div>
      </header>
      <div className="strip">
        <div className="in">
          <div><b>{circuit ? `${(circuit.length / 1000).toFixed(3)} km` : "–"}</b><span>One lap</span></div>
          <div><b>{circuit?.turns ?? circuit?.corners.length ?? "–"}</b><span>Corners</span></div>
          <div><b>{best ? `${Math.max(...best.speed)} km/h` : "–"}</b><span>Top speed on this lap</span></div>
          <div><b>{best ? lapTime(best.time) : "–"}</b><span>{driver && circuit ? `${driver.last}, fastest race lap ${circuit.year}` : "Fastest race lap"}</span>
            {circuit && best && <Helmet who={{ year: circuit.year, code: best.driver, team: best.team, second: best.second }} number />}
          </div>
        </div>
      </div>
    </>
  );
}

/** True once an element is close to the screen, so that big files load only when they are needed. */
function useNear(): [React.RefObject<HTMLDivElement | null>, boolean] {
  const ref = useRef<HTMLDivElement>(null), [near, set] = useState(false);
  useEffect(() => {
    if (!ref.current || near) return;
    const o = new IntersectionObserver(([e]) => e.isIntersecting && set(true), { rootMargin: "600px" });
    o.observe(ref.current);
    return () => o.disconnect();
  }, [near]);
  return [ref, near];
}

function RaceSection({ race, picker }: { race: HomeRace; picker: React.ReactNode }) {
  const [ref, near] = useNear();
  const file = useData<RaceFile>(near ? `races/${race.id}.json` : null);
  const traces = useData<Traces>(near ? `races/${race.id}-traces.json` : null);
  const circuit = useData<Circuit>(near ? `circuits/${race.id}.json` : null);
  const engine = useMemo(() => file && new Engine(file), [file]);
  const people = useMemo(() => lineUpOf(race), [race]);
  const [picked, choose] = useState(() => { const d = recall("driver"); return d && race.teams[d] ? d : race.climb.code; }), pick = useCallback((c: string) => { choose(c); keep("driver", c); }, []);
  const { climb } = race, [a, b] = race.close.map((code) => ({ code, trace: traces?.laps[code].at(-1) }));
  const gap = a.trace && b.trace ? b.trace.time - a.trace.time : 0;
  return (
    <>
      <section className="block" id="race" ref={ref}>
        <div className="in">
          <div className="head">
            <div>
              <h2>{place(race.event)} {race.year}</h2>
              <p className="lead">{race.why}. {personOf(race.year, climb.code).last} went from {ordinal(climb.start)} after lap 1 to {ordinal(climb.end)}. Pick a driver to follow.</p>
            </div>
            {picker}
          </div>
          {file && circuit && engine
            ? <ReplayPanel file={file} circuit={circuit} engine={engine} begin={race.incident ? race.incident.at - 8 + BEHIND : 0} picked={picked} pick={pick} auto />
            : <div className="rep"><div className="wait" style={{ gridColumn: "1 / -1", height: 686 }}>Loading the race</div></div>}
        </div>
      </section>
      {circuit && traces && a.trace && b.trace && (
        <Telemetry year={race.year} circuit={circuit} traces={traces} people={people} one={{ code: a.code, trace: a.trace }} two={{ code: b.code, trace: b.trace }}
          title={`${a.trace.lap === b.trace.lap ? "Same lap, same tyres" : "Same tyres"}, ${gap >= 0.95 && gap < 1.05 ? "one second" : gap >= 1 ? `${gap.toFixed(1)} seconds` : `${gap.toFixed(2)} seconds`} apart`}
          lead={`The best laps of ${personOf(race.year, a.code).last} and ${personOf(race.year, b.code).last}. Zoom into some corners, or move along the lap.`}>
          <PaceNote race={race.id} year={race.year} a={a.code} b={b.code} gap={gap} />
        </Telemetry>
      )}
    </>
  );
}

function useDrawing(draw: (c: CanvasRenderingContext2D, w: number, h: number) => void) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const s: Surface = new Surface(canvas.current!, () => { s.c.clearRect(0, 0, s.w, s.h); draw(s.c, s.w, s.h); });
    return () => s.destroy();
  }, [draw]);
  return canvas;
}

/** The finished features of a group, for the chosen race. */
function More({ group, race }: { group: string; race: string }) {
  const list = Object.values(features).filter((f) => f.group === group && f.path !== "replay");
  return list.length ? <p className="more">{list.map((f) => <a key={f.n} href={featureLink(f.path.split("/")[1], race)}>{f.name}</a>)}</p> : null;
}

function Four({ race }: { race: HomeRace }) {
  const people = useMemo(() => lineUpOf(race), [race]);
  const { pair, stops, climb, id, year } = race, last = (c: string) => personOf(year, c).last;
  const best = stops[0], from = Math.floor(best.seconds - 0.05), most = stops.at(-1)!.seconds - from;
  return (
    <div className="four">
      {race.incident ? <Incident race={race} incident={race.incident} people={people} /> : <NoIncident race={race.id} />}
      <article id="drivers" tabIndex={-1}>
        <div className="vs">{pair.map((p, i) => <Helmet key={p.code} who={people.get(p.code)!} turned={i === 1} />)}</div>
        <h2><a href="#/drivers">Drivers</a></h2>
        <p>Where was {last(pair[0].code)} {(pair[1].time - pair[0].time).toFixed(1)} seconds faster than {last(pair[1].code)} in the same car?</p>
        <Pair race={race} />
        <div className="cta"><a className="b" href={replayLink(id, { lap: "end", d: pair[0].code, vs: pair[1].code })}>Compare them</a></div>
        <More group="Drivers" race={id} />
      </article>
      <article id="constructors" tabIndex={-1}>
        <h2><a href="#/constructors">Constructors</a></h2>
        <p>Who got through the pit lane fastest?</p>
        <ol className="stops">
          {stops.map((s) => (
            <li key={`${s.code}${s.lap}`}>
              <Helmet who={people.get(s.code)!} /><Plate year={year} team={s.team} /><span title={`${personOf(year, s.code).name}, ${s.team}, lap ${s.lap}`}>{s.code}</span>
              <i style={{ width: `${((s.seconds - from) / most) * 100}%` }} /><b>{s.seconds.toFixed(1)}</b>
            </li>
          ))}
        </ol>
        <p>Seconds in the pit lane, entry to exit. Bars start at {from}.</p>
        <div className="cta"><a className="b" href={replayLink(id, { t: Math.max(0, Math.round(best.at - 10)), d: best.code })}>Watch {last(best.code)}'s stop</a></div>
        <More group="Constructors" race={id} />
      </article>
      <article id="races" tabIndex={-1}>
        <div className="vs"><Helmet who={people.get(climb.code)!} number /></div>
        <h2><a href="#/races">Races</a></h2>
        <p>How did {last(climb.code)} get from {ordinal(climb.start)} to {ordinal(climb.end)}?</p>
        <Climb race={race} />
        <div className="cta"><a className="b black" href={replayLink(id, { d: climb.code })}>Replay it</a></div>
        <More group="Races" race={id} />
      </article>
    </div>
  );
}

/** A race in which race control noted no two cars together, as far as we could find them in the data. */
function NoIncident({ race }: { race: string }) {
  return (
    <article id="incidents" tabIndex={-1}>
      <h2><a href="#/incidents">Incidents</a></h2>
      <p>No incident between two cars was found in the data of this race. Other questions remain: where did a driver lose time, and who went off the track?</p>
      <div className="cta"><a className="b black" href={featureLink("mistakes", race)}>Look for mistakes</a></div>
      <More group="Incidents" race={race} />
    </article>
  );
}

function Incident({ race, incident: i, people }: { race: HomeRace; incident: NonNullable<HomeRace["incident"]>; people: People }) {
  const { year, id } = race, circuit = useData<Circuit>(`circuits/${id}.json`);
  const [said, say] = useState<boolean | null>(null);
  const [a, b] = i.cars, last = (c: string) => personOf(year, c).last;
  const draw = useCallback((c: CanvasRenderingContext2D, w: number, h: number) => {
    if (!circuit) return;
    const p = new Track(circuit.points, 400).shape(0), k = Math.round(i.place * 400) % 400;
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (let j = 0; j <= 400; j++) { x0 = Math.min(x0, p[j * 2]); x1 = Math.max(x1, p[j * 2]); y0 = Math.min(y0, p[j * 2 + 1]); y1 = Math.max(y1, p[j * 2 + 1]); }
    // Close enough to see the corner: about 1100 metres of track from side to side.
    const S = Math.max(Math.min(w / (x1 - x0), h / (y1 - y0)) * 2.1, w / 1100), X = w * 0.42 - p[k * 2] * S, Y = h * 0.5 - p[k * 2 + 1] * S;
    const q = (j: number): [number, number] => { const m = ((j % 400) + 400) % 400; return [X + p[m * 2] * S, Y + p[m * 2 + 1] * S]; };
    c.lineJoin = c.lineCap = "round";
    c.beginPath();
    c.moveTo(...q(0));
    for (let j = 1; j <= 400; j++) c.lineTo(...q(j));
    c.strokeStyle = "#0a0a0b";
    c.lineWidth = 44;
    c.stroke();
    c.strokeStyle = "#ff5a4e";
    c.lineWidth = 1.5;
    c.setLineDash([10, 12]);
    c.stroke();
    c.setLineDash([]);
    const [px, py] = q(k), [nx, ny] = q(k + 2), [ox, oy] = q(k - 2), angle = Math.atan2(ny - oy, nx - ox), sx = -Math.sin(angle), sy = Math.cos(angle);
    c.strokeStyle = "#fff";
    c.lineWidth = 2;
    c.beginPath();
    c.arc(px, py, 44, 0, 7);
    c.stroke();
    const flip = sx < 0 ? 1 : -1; // the first car goes on the left, next to its name
    [[a, 1, 0.22], [b, -1, -0.12]].forEach(([code, s, lean]) => {
      const m = (s as number) * 11 * flip, who = people.get(code as string)!;
      c.save();
      c.translate(px + sx * m + Math.cos(angle) * (s as number) * -4, py + sy * m + Math.sin(angle) * (s as number) * -4);
      c.rotate(angle + (lean as number));
      drawCar(c, teamOf(year, who.team), who.second, 40);
      c.restore();
    });
    type(c, 20, 850);
    c.textAlign = "center";
    for (const [code, s] of [[a, 1], [b, -1]] as const) {
      // Each name stands on its own car's side of the circle.
      const wide = c.measureText(code).width + 14, m = s * flip, away = 50 + Math.abs(sx) * (wide / 2 + 4) + Math.abs(sy) * 17, x = px + sx * m * away, y = py + sy * m * away;
      c.fillStyle = "#0a0a0b";
      c.fillRect(x - wide / 2, y - 13, wide, 26);
      c.fillStyle = "#fff";
      c.fillText(code, x, y + 7);
    }
    c.textAlign = "left";
  }, [circuit, i, a, b, people, year]);
  const canvas = useDrawing(draw);
  return (
    <article id="incidents" tabIndex={-1}>
      <h2><a href="#/incidents">Incidents</a></h2>
      <p>{i.offence === "causing a collision" ? `${last(a)} and ${last(b)} touch at turn ${i.turn}.` : `Race control notes ${last(a)} and ${last(b)} at turn ${i.turn}${i.offence ? `, for ${i.offence}` : ", without naming an offence"}.`} Penalty or not?</p>
      <div className="vs"><Helmet who={people.get(a)!} /><Helmet who={people.get(b)!} turned /></div>
      <canvas ref={canvas} role="img" aria-label={`Turn ${i.turn} from above, with the cars of ${last(a)} and ${last(b)} side by side`} />
      <div className="cta" aria-live="polite">
        {said === null
          ? <><button className="b black" onClick={() => say(true)}>Penalty</button><button className="b black" onClick={() => say(false)}>No penalty</button></>
          : <><p>{said === i.penalty ? "Same as the stewards." : "The stewards decided otherwise."} {i.penalty && i.who ? `${last(i.who)} got ${i.outcome} for ${i.reason}.` : "They took no further action."}</p>
            <a className="b black" href={replayLink(id, { t: Math.max(0, Math.round(i.at - 10)), d: a })}>Watch it</a></>}
      </div>
      <More group="Incidents" race={id} />
    </article>
  );
}

function Pair({ race }: { race: HomeRace }) {
  const [p, q] = race.pair, last = (c: string) => personOf(race.year, c).last;
  const draw = useCallback((c: CanvasRenderingContext2D, w: number, h: number) => {
    const all = [...p.speed, ...q.speed], lo = Math.min(...all), hi = Math.max(...all), Y = (v: number) => h - 10 - ((v - lo) / (hi - lo)) * (h - 52);
    c.fillStyle = "rgba(225,6,0,.85)";
    for (let i = 0; i < w; i += 2) {
      const a = read(p.speed, i / w), b = read(q.speed, i / w);
      if (a > b) c.fillRect(i, Y(a), 2, Y(b) - Y(a));
    }
    c.lineJoin = "round";
    c.lineWidth = 1.5;
    for (const [s, color] of [[q, "#a3a1a6"], [p, "#fff"]] as const) {
      c.beginPath();
      s.speed.forEach((v, i) => (i ? c.lineTo((i / (s.speed.length - 1)) * w, Y(v)) : c.moveTo(0, Y(v))));
      c.strokeStyle = color;
      c.stroke();
    }
    type(c, 16, 800);
    c.fillStyle = "#fff";
    c.fillText(`${last(p.code)} ${lapTime(p.time)}`, 0, 14);
    c.fillStyle = "#b9b6ba";
    c.textAlign = "right";
    c.fillText(`${last(q.code)} ${lapTime(q.time)}`, w, 14);
    c.textAlign = "left";
  }, [race]);
  const canvas = useDrawing(draw);
  return <canvas ref={canvas} role="img" aria-label={`Speed over one lap. Red marks where ${last(p.code)} was faster than ${last(q.code)}.`} />;
}

function Climb({ race }: { race: HomeRace }) {
  const { positions, start, end, code } = race.climb;
  const draw = useCallback((c: CanvasRenderingContext2D, w: number, h: number) => {
    const n = positions.length, top = Math.min(...positions), low = Math.max(...positions), X = (i: number) => 66 + (i / (n - 1)) * (w - 66 - 74), Y = (p: number) => 26 + ((p - top) / Math.max(1, low - top)) * (h - 52);
    const line = () => positions.forEach((p, i) => { if (i) c.lineTo(X(i), Y(positions[i - 1])); c.lineTo(X(i), Y(p)); });
    c.beginPath();
    c.moveTo(X(0), h);
    line();
    c.lineTo(X(n - 1), h);
    c.fillStyle = "#e10600";
    c.fill();
    c.beginPath();
    line();
    c.strokeStyle = "#fff";
    c.lineWidth = 2.5;
    c.stroke();
    type(c, 30, 850);
    c.fillStyle = "#fff";
    c.textAlign = "right";
    c.fillText(ordinal(start), 56, Y(positions[0]) + 8);
    c.textAlign = "left";
    c.fillText(ordinal(end), X(n - 1) + 10, Y(positions[n - 1]) + 10);
    type(c, 13, 650);
    c.fillText("Lap 1", X(0) + 8, h - 10);
    c.textAlign = "right";
    c.fillText(`Lap ${n}`, X(n - 1) - 8, h - 10);
    c.textAlign = "left";
  }, [positions, start, end]);
  const canvas = useDrawing(draw);
  return <canvas ref={canvas} role="img" aria-label={`${personOf(race.year, code).name}: ${ordinal(start)} after lap 1, ${ordinal(end)} at the end`} />;
}
