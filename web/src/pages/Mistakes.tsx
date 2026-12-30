import { useMemo, useState } from "react";
import type { Mistake, Mistakes as Data } from "../lib/data";
import { KIND, mistakeSay, mistakesSay } from "../lib/cases";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { secs } from "../lib/say";
import type { Runner } from "../lib/trackview";
import { Helmet, Plate, Tyre, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { firstOf } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";
import { useShows } from "../ui/shows";

const TITLE = "Where did it possibly go wrong?";
export default function Mistakes({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Data>(shown && `races/${shown.race.id}-mistakes.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

const W = 1000, H = 250;
/** Speed through the corner on this lap, over the driver's usual lap. */
function Corner({ m, step }: { m: Mistake; step: number }) {
  const all = [...m.now, ...m.usual].filter((v): v is number => v !== null), lo = Math.min(...all) - 10, hi = Math.max(...all) + 10, n = m.now.length;
  const X = (i: number) => (i / (n - 1)) * W, Y = (v: number) => H - ((v - lo) / (hi - lo)) * H;
  const path = (s: (number | null)[]) => s.map((v, i) => (v === null ? "" : `${i && s[i - 1] !== null ? "L" : "M"}${X(i).toFixed(1)} ${Y(v).toFixed(1)}`)).join("");
  const side = Math.round(((n - 1) / 2) * step / 10) * 10;
  return (
    <figure className="corner trace-in">
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`Speed around turn ${m.corner}: slowest ${Math.min(...m.now.filter((v): v is number => v !== null))} km/h on this lap, ${Math.min(...m.usual.filter((v): v is number => v !== null))} km/h usually`}>
        <line x1={W / 2} x2={W / 2} y1={0} y2={H} stroke="#5c5b63" vectorEffect="non-scaling-stroke" />
        <path d={path(m.usual)} fill="none" stroke="#a3a1a6" strokeWidth="2.5" vectorEffect="non-scaling-stroke" />
        <path d={path(m.now)} fill="none" stroke="#ff3b2e" strokeWidth="3.5" vectorEffect="non-scaling-stroke" />
      </svg>
      <figcaption><span>{side} m before</span><span>Turn {m.corner}</span><span>{side} m after</span></figcaption>
      <p className="cap key"><i style={{ background: "#ff3b2e" }} />This lap<i style={{ background: "#a3a1a6" }} />The driver's usual lap<span className="quiet">{Math.round(lo + 10)} to {Math.round(hi - 10)} km/h</span></p>
    </figure>
  );
}

function Page({ race, circuit, people, data }: Shown & { data: Data }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, [at, pick] = useState(() => firstOf(data.laps, (l) => [l.code])), m = data.laps[at] as Mistake | undefined;
  useShows([m?.code], data.laps.map((l) => l.code));
  const pieces = useMemo(() => (m ? [{ from: Math.max(0, m.at - data.before / circuit.length), to: Math.min(1, m.at + data.after / circuit.length), color: "#ff3b2e", wide: 11 }] : []), [m, data, circuit]);
  const strong = useMemo(() => new Set(m ? [m.corner] : []), [m]);
  const who = m && people.get(m.code), car = useMemo<Runner[]>(() => (m && who ? [{ code: m.code, team: teamOf(year, who.team), second: who.second, ghost: false, from: 0, at: m.at }] : []), [m, who, year]);
  const { canvas } = useTrack(circuit, pieces, strong, undefined, car, { key: `${at}`, ms: 1200 });
  return (
    <Feature id="mistakes" race={race.id} title={TITLE} say={m ? mistakeSay(m, last) : mistakesSay(data)}
      facts={[{ value: data.laps.length, label: `Laps that stand out, of ${data.searched.toLocaleString("en")} searched` }, { value: m ? secs(m.lost) : "–", label: "Lost around this corner" }, { value: m ? secs(Math.max(0, m.next)) : "–", label: "Lost at the next worst corner of the lap" }]}
      notes={<details>
        <summary>What is searched, and what cannot be seen</summary>
        <div>
          <p>{mistakesSay(data)}</p>
          <p>A lap stands out when one corner costs at least {data.limits.lost} s, more than any other corner and at least {data.limits.times} times this driver's usual spread there. The clearest come first. Laps with a pit stop, a safety car or missing telemetry are not searched, nor is lap 1.</p>
          <p>These limits were set on laps of 2018 to 2023 on which race control wrote that a car spun or left the track and carried on. With each season read by limits set on the others, {data.known.found} of {data.known.noted} such laps were found, and {data.known.others_picked} of {data.known.other_laps} other laps were picked too.</p>
          <p>When {data.cars} or more cars stand out on the same lap, something on the track slowed them all, so none of them is shown.{data.together ? ` ${data.together} ${data.together === 1 ? "lap was" : "laps were"} left out here for that reason.` : ""} A car that brakes much earlier than usual may only be letting someone by, and the page says so.</p>
          <p>The source gives every position on one line. A car that runs wide looks the same as one on the usual line, and only its speed can hint at it. Traffic or a slower car ahead can look like a mistake.</p>
        </div>
      </details>}>
      <div className="split">
        <ol className="list" aria-label="Laps that stand out">
          {data.laps.map((q, i) => (
            <li key={`${q.code}${q.lap}`}><button aria-pressed={i === at} onClick={() => pick(i)}>
              <span className="heads">{people.get(q.code) && <Helmet who={people.get(q.code)!} />}</span><span><b>{q.code}, turn {q.corner}</b><small>Lap {q.lap}</small></span><b>{secs(q.lost, 1)}</b>
            </button></li>
          ))}
        </ol>
        <div className="stage">
          {m && who && <div className="who">
            <span className="duo"><Helmet who={who} number /><span><b>{last(m.code)}</b><br /><Plate year={year} team={who.team} /></span></span>
            <p className="cap">{KIND[m.kind][0].toUpperCase() + KIND[m.kind].slice(1)}<br />Lap {m.lap}, {secs(m.loss, 1)} slower than usual in all <Tyre kind={m.compound} /></p>
            <a className="b dark" href={replayLink(race.id, { lap: m.lap, d: m.code })}>Watch the lap</a>
          </div>}
          <canvas ref={canvas} className="plan" role="img" aria-label={m ? `The circuit, with turn ${m.corner} in red` : "The circuit"} />
          {m && <Corner key={at} m={m} step={data.step} />}
        </div>
      </div>
    </Feature>
  );
}
