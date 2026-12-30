import { useEffect, useMemo, useState } from "react";
import { freeSay, lateSay, periodName, safetySay, stopNote } from "../lib/chain";
import type { Lucky, Safety } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { keep, recall, useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Helmet, useData } from "../ui/bits";
import { SeeOne } from "../ui/RacePicker";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

const TITLE = "Who was lucky with the safety car?";
export default function SafetyCarLuck({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Safety>(shown && `races/${shown.race.id}-safety.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Safety; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, [k, choose] = useState(0), p = data.periods[k] as Safety["periods"][number] | undefined, [after, show] = useState(true), { motion } = useSettings();
  // The field bunches up: first as it was before, then as it was after.
  useEffect(() => { if (!motion || !p) return; show(false); const t = setTimeout(() => show(true), 1300); return () => clearTimeout(t); }, [k, motion]); // eslint-disable-line react-hooks/exhaustive-deps
  const best = (q: Lucky[]) => [...q].sort((a, b) => Math.abs(b.places) - Math.abs(a.places))[0]?.drv ?? null;
  const [asked, pick] = useState(() => query.get("d") ?? recall("driver")), code = p ? (p.cars.some((c) => c.drv === asked) ? asked : best(p.cars)) : null, me = p?.cars.find((c) => c.drv === code);
  useShows([code], p ? p.cars.map((c) => c.drv) : []);
  const rows = p ? [...p.cars].sort((a, b) => (after ? a.after - b.after : a.before - b.before)) : [];
  // The field on the real circuit, spread by the gaps at the line: strung out before, bunched up after.
  const cars = useMemo<Runner[]>(() => {
    if (!p || !me) return [];
    const first = p.cars.find((c) => (after ? c.after : c.before) === 1)!, gap = after ? me.gap_after : me.gap_before, was = after ? me.gap_before : me.gap_after;
    return [[first.drv, 0.99], [me.drv, 0.99 - Math.min(0.9, gap / data.lap_time)]].filter(([c], i) => i === 0 || c !== first.drv).flatMap(([c, at]) => { const w = people.get(c as string); return w ? [{ code: w.code, team: teamOf(year, w.team), second: w.second, ghost: false, from: c === first.drv ? 0.99 : 0.99 - Math.min(0.9, was / data.lap_time), at: at as number }] : []; });
  }, [p, me, after, people, year, data]);
  const pieces = useMemo(() => (cars.length === 2 ? [{ from: cars[1].at, to: cars[0].at, color: "#ff3b2e", wide: 9 }] : []), [cars]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: `${k}${code}${after}` });
  const usual = data.usual_stop, under = data.periods.reduce((s, q) => s + q.stops, 0), late = p && lateSay(p, last), free = p && freeSay(p, data.just, last);
  return (
    <Feature id="safety" race={race.id} title={TITLE} say={safetySay(data, k, code, last)}
      facts={[{ value: data.periods.length, label: data.periods.length === 1 ? "Period that can be measured" : "Periods that can be measured" }, { value: me ? `${me.places > 0 ? "+" : me.places < 0 ? "−" : ""}${Math.abs(me.places)}` : "–", label: me ? `Places for ${last(me.drv)}` : "No car to follow" },
        { value: under, label: "Paid stops made during them" }, { value: usual.places === null ? "–" : Math.abs(usual.places).toFixed(1), label: usual.stops ? `Places a stop cost on a clear track, from ${usual.stops} ${usual.stops === 1 ? "stop" : "stops"}` : "No stop on a clear track" }]}
      notes={<details>
        <summary>What is measured, and what luck means here</summary>
        <div>
          <p>The order at the end of the last lap before the safety car, virtual safety car or red flag is compared with the order at the end of its last lap, among the cars that ended both. If a car stopped on that last lap, the order one lap later is used for everyone: at the line, a car in the pit lane still has its old place. Periods that began on the first two laps or lasted until the flag are left out.</p>
          <p>What a stop costs is measured in the same way everywhere: from the lap before the stop to the end of the lap out of the pits. A tyre change while the race is stopped by a red flag costs no pit stop, so it is called free and not counted as a stop.</p>
          <p>While everyone drives slowly, a stop costs fewer places. A car that had stopped just before gets nothing from that. Luck means only this: places and time gained or lost through the moment at which it happened. It does not judge anyone's decision.</p>
          <p>A car that stopped during the period may lose a place now and gain it back later, when others still have to stop. This page only shows the places at the end of the period.</p>
        </div>
      </details>}>
      <div className="chase">
        {data.periods.length > 1 && <div className="who"><div className="zoom" role="group" aria-label="Period">{data.periods.map((q, i) => <button key={q.first} aria-pressed={i === k} onClick={() => choose(i)}>{periodName(q)}</button>)}</div></div>}
        <div className="diagnose">
          <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={me ? `The circuit with the leader and ${last(me.drv)}, ${(after ? me.gap_after : me.gap_before).toFixed(1)} seconds apart` : "The circuit"} />
            {p && me ? <><p className="cap">{last(me.drv)} and the leader {after ? (p.end > p.last ? `after lap ${p.end}` : "at the end of it") : "before it"}, {(after ? me.gap_after : me.gap_before).toFixed(1)} s apart.</p>
              <div className="cta"><div className="zoom" role="group" aria-label="Moment"><button aria-pressed={!after} onClick={() => show(false)}>Before</button><button aria-pressed={after} onClick={() => show(true)}>After</button></div><a className="b dark" href={replayLink(race.id, { lap: p.first, d: me.drv })}>Watch it</a></div></>
              : <p className="cap">No safety car period of this race began after lap 2 and ended before the flag. Only such a period can be measured.</p>}</div>
          {p ? <ol className="lucky" style={{ height: rows.length * 38 }}>
            {p.cars.map((c) => { const at = rows.indexOf(c); return (
              <li key={c.drv} style={{ transform: `translateY(${at * 38}px)` }}><button aria-pressed={c.drv === code} onClick={() => { pick(c.drv); keep("driver", c.drv); }} aria-label={`${last(c.drv)}: ${c.before} before, ${c.after} after`}>
                <span className="n">{after ? c.after : c.before}</span>{people.get(c.drv) ? <Helmet who={people.get(c.drv)!} /> : <span />}<b>{c.drv}</b><small>{stopNote(c)}</small><b className={c.places > 0 ? "won" : c.places < 0 ? "lost" : "lost level"}>{c.places > 0 ? `+${c.places}` : c.places < 0 ? `−${-c.places}` : "0"}</b>
              </button></li>
            ); })}
          </ol> : <div className="none-here"><p className="none">No safety car period to measure.</p><p className="cap"><SeeOne page="safety" race={race.id} /></p></div>}
        </div>
        {(late || free) && <div className="pad">{late && <p className="cap">{late}</p>}{free && <p className="cap">{free}</p>}</div>}
      </div>
    </Feature>
  );
}
