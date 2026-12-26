import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { pairColors } from "../lib/color";
import type { Circuit, Trace, Traces } from "../lib/data";
import { lapTime, TYRES } from "../lib/format";
import { personOf, teamOf } from "../lib/grid";
import { useSettings } from "../lib/settings";
import accuracy from "../lib/accuracy.json";
import { cornerGroups, speedOf, TelemetryChart, timeOf, type Side } from "../lib/telemetry";
import { nearestCorner } from "../lib/track";
import { read } from "../lib/surface";
import { Helmet, type lineUp } from "./bits";

export type Entry = { code: string; trace: Trace };

/** Two laps compared: speed, who is faster where, and the time lost so far. */
export function Telemetry({ year, circuit, traces, people, one, two, title, lead, children }: {
  year: number; circuit: Circuit; traces: Traces; people: ReturnType<typeof lineUp>; one: Entry; two: Entry; title: string; lead: string; children?: ReactNode;
}) {
  const { motion } = useSettings();
  const canvas = useRef<HTMLCanvasElement>(null);
  const chart = useRef<TelemetryChart | null>(null);
  const [first, second] = one.trace.time <= two.trace.time ? [one, two] : [two, one];
  const groups = useMemo(() => cornerGroups(circuit.corners), [circuit]);
  const [zoom, setZoom] = useState(-1);
  const [spot, setSpot] = useState<number | null>(null);
  const colors = pairColors(teamOf(year, people.get(first.code)!.team).main, teamOf(year, people.get(second.code)!.team).main);
  const sides = useMemo(() => {
    const side = (e: Entry, color: string): Side => {
      const speed = speedOf(e.trace);
      return { code: e.code, last: personOf(year, e.code).last, color, speed, time: timeOf(speed, e.trace, traces.sectors), gaps: e.trace.gaps };
    };
    return [side(first, colors.a), side(second, colors.b)] as const;
  }, [first.trace, second.trace, colors.a, colors.b, traces, year]);
  useEffect(() => {
    const c = new TelemetryChart(canvas.current!, circuit.corners, sides[0], sides[1]);
    chart.current = c;
    return () => { c.destroy(); chart.current = null; };
    // The chart is made once for a circuit; new laps are handed to it below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [circuit]);
  useEffect(() => { chart.current?.set(sides[0], sides[1]); }, [sides]);
  useEffect(() => { if (chart.current) chart.current.motion = motion; }, [motion, circuit]);
  const look = (i: number) => {
    setZoom(i);
    setSpot(null);
    chart.current?.zoom(i < 0 ? null : groups[i]);
  };
  const keys = (e: KeyboardEvent) => {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    e.stopPropagation();
    setSpot(chart.current?.step(e.key === "ArrowRight" ? 0.01 : -0.01) ?? null);
  };
  const words = () => {
    if (spot === null || !chart.current) return `${sides[0].last} is quicker by ${(second.trace.time - first.trace.time).toFixed(3)} seconds over the lap`;
    const v = chart.current.at(spot), c = nearestCorner(circuit.corners, spot);
    return `${c ? `Turn ${c}. ` : ""}${sides[0].last} ${Math.round(v.a)}, ${sides[1].last} ${Math.round(v.b)} kilometres an hour. Gap ${v.gap.toFixed(2)} seconds`;
  };
  const card = (e: Entry, color: string, turned: boolean, note: string | null) => (
    <div className="duo">
      <Helmet who={people.get(e.code)!} number={!turned} turned={turned} />
      <div>
        <span className="key"><i style={{ background: color }} />{personOf(year, e.code).last}{note && <small>shown in {note}</small>}</span>
        <b>{lapTime(e.trace.time)}</b> <small>lap {e.trace.lap}, {TYRES[e.trace.tyre].toLowerCase()}</small>
      </div>
    </div>
  );
  return (
    <section className="block tel" id="telemetry">
      <div className="in">
        <h2>{title}</h2>
        <p className="lead">{lead}</p>
        <div className="who">
          {card(first, colors.a, false, null)}
          {card(second, colors.b, true, colors.name)}
          {children}
          <div className="zoom" role="group" aria-label="Part of the lap">
            {[{ name: "Full lap" }, ...groups].map((g, i) => <button key={g.name} aria-pressed={zoom === i - 1} onClick={() => look(i - 1)}>{g.name}</button>)}
          </div>
        </div>
        <canvas ref={canvas} className="chart" tabIndex={0} role="slider" aria-label="Speed of both drivers around the lap, and the time between them. Use the arrow keys to move along the lap."
          aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round((spot ?? 0) * 100)} aria-valuetext={words()} onKeyDown={keys}
          onPointerMove={(e) => setSpot(chart.current?.point(e.clientX) ?? null)} onPointerDown={(e) => setSpot(chart.current?.point(e.clientX) ?? null)} onPointerLeave={(e) => { if (e.pointerType === "mouse") { chart.current?.point(null); setSpot(null); } }} />
        <div className="notes" style={{ marginTop: 22 }}>
          <details>
            <summary>The same laps as a table</summary>
            <div>
              <table>
                <thead><tr><th scope="col">Turn</th><th scope="col">{sides[0].last}, slowest km/h</th><th scope="col">{sides[1].last}, slowest km/h</th><th scope="col">Gap after it, seconds</th></tr></thead>
                <tbody>{circuit.corners.map((c) => <tr key={c.name}><th scope="row">{c.name}</th>{sides.map((s) => <td key={s.code}>{Math.round(slowest(s.speed, c.at))}</td>)}<td>{(read(sides[1].time, c.at) - read(sides[0].time, c.at)).toFixed(2)}</td></tr>)}</tbody>
              </table>
              <p>Where the source has no speed reading for more than 0.6 seconds, the line is faded and nobody is called faster. A speed that is only repeated while the car slows down or speeds up counts as no reading. Long holes, from 1.8 seconds or 1.2 under braking, are worked out from the car's measured positions.</p>
              <p>The gap is exact at the end of each official sector. In between, it is typically {accuracy[circuit.id as keyof typeof accuracy]} seconds off in this race.</p>
            </div>
          </details>
        </div>
      </div>
    </section>
  );
}
const slowest = (v: Float32Array, at: number) => {
  let low = Infinity;
  for (let k = -0.015; k <= 0.015; k += 0.003) low = Math.min(low, read(v, at + k));
  return low;
};
