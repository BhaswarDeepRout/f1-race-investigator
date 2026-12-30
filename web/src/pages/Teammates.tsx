import { useEffect, useMemo, useRef, useState } from "react";
import { onBlack, pairColors } from "../lib/color";
import type { Mates } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { keep, recall } from "../lib/settings";
import { disagree, matesSay, secs, signed } from "../lib/say";
import { Helmet, Plate, useData } from "../ui/bits";
import { slowed } from "../lib/season";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import type { Runner } from "../lib/trackview";
import { useTrack } from "../ui/useTrack";
import { crewOf, useShows } from "../ui/shows";

const EVEN = 0.01; // seconds: a smaller gap in one corner is shown as level

/** How long the two cars take for the lap, in ms. The ribbon below grows as they pass. */
const LAP = 2400;
const TITLE = "Which teammate was faster?";
export default function Teammates({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Mates>(shown && `races/${shown.race.id}-mates.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} race={shown.race} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Mates; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last;
  const [team, choose] = useState(() => {
    const d = query.get("d") ?? recall("driver"), mine = data.teams.find((t) => t.drivers.includes(d ?? "") && t.gap !== undefined);
    return (mine ?? data.teams.filter((t) => t.gap !== undefined).sort((a, b) => b.laps - a.laps)[0] ?? data.teams[0]).team;
  });
  const [spot, look] = useState<string | null>(null);
  useShows(crewOf(people, [team]), crewOf(people, data.teams.filter((x) => x.gap !== undefined).map((x) => x.team)));
  const t = data.teams.find((x) => x.team === team)!, [a, b] = t.drivers, main = teamOf(year, team).main, colors = pairColors(main, main);
  const pick = (name: string) => {
    choose(name);
    look(null);
    const crew = data.teams.find((x) => x.team === name)!.drivers;
    if (!crew.includes(recall("driver") ?? "")) keep("driver", crew[0]);
  };
  const colorOf = (gap: number) => (Math.abs(gap) < EVEN ? "#5c5b63" : gap > 0 ? colors.a : colors.b);
  const pieces = useMemo(() => (t.corners ?? []).map((c, i) => ({ from: data.edges[i], to: data.edges[i + 1], color: colorOf(c.gap), wide: spot === c.name ? 13 : 7 })), [t, spot, data]); // eslint-disable-line react-hooks/exhaustive-deps
  const strong = useMemo(() => new Set(spot ? [spot] : []), [spot]);
  const cars = useMemo<Runner[]>(() => (t.gap === undefined ? [] : t.drivers.map((c, i) => ({ code: c, team: teamOf(year, team), second: people.get(c)!.second, ghost: false, from: 0, at: 1 - Math.max(0, i ? t.gap! : -t.gap!) / (circuit.lap?.time ?? 85) }))), [t, team, people, year, circuit]);
  const { canvas, view } = useTrack(circuit, pieces, strong, undefined, cars, { key: team, ms: LAP }), rail = useRef<HTMLOListElement>(null);
  useEffect(() => {
    const r = rail.current, on = r?.querySelector<HTMLElement>("[aria-pressed=true]");
    if (r && on && r.scrollWidth > r.clientWidth) r.scrollLeft = on.offsetLeft - r.offsetLeft - (r.clientWidth - on.offsetWidth) / 2;
  }, [team]);
  const most = Math.max(0.05, ...(t.corners ?? []).map((c) => Math.abs(c.gap))), at = t.corners?.find((c) => c.name === spot);
  const side = (code: string, color: string, turned: boolean, name: string | null) => (
    <div className="duo">
      <Helmet who={people.get(code)!} number={!turned} turned={turned} />
      <div>
        <span className="key"><i style={{ background: color }} />{last(code)}{name && <small>shown in {name}</small>}</span>
        {t.faster && <><b>{t.faster[turned ? 1 : 0]}</b> <small>of {t.laps} laps quicker</small></>}
      </div>
    </div>
  );
  return (
    <Feature id="teammates" race={race.id} title={TITLE} say={matesSay(t, last)} warn={slowed(race.id)}
      facts={t.sectors && [
        { value: secs(t.gap!, 3), label: `${last(t.gap! > 0 ? a : b)} faster, middle of ${t.laps} laps` },
        ...t.sectors.map((v, i) => ({ value: secs(v, 3), label: Math.abs(v) < 0.0005 ? `Sector ${i + 1}, level` : `Sector ${i + 1}, ${last(v > 0 ? a : b)} faster` })),
      ]}
      notes={<details>
        <summary>Every corner as a table</summary>
        <div>
          <table>
            <thead><tr><th scope="col">Turn</th><th scope="col">{last(a)}, slowest km/h</th><th scope="col">{last(b)}, slowest km/h</th><th scope="col">Faster around it</th></tr></thead>
            <tbody>{t.corners?.map((c) => <tr key={c.name}><th scope="row">{c.name}</th><td>{Math.round(c.a)}</td><td>{Math.round(c.b)}</td><td>{Math.abs(c.gap) < 0.005 ? "level" : `${last(c.gap > 0 ? a : b)} by ${secs(c.gap)}`}</td></tr>)}</tbody>
          </table>
          <p>Each number is the middle one of {t.laps} shared laps. A corner's part of the lap reaches halfway to its neighbours. The sectors are the official times. The 95% range of the lap gap is {t.low === undefined ? "not known" : `${signed(t.low)} to ${signed(t.high!)} s`}, where a plus means that {last(a)} was faster.</p>
        </div>
      </details>}>
      <div className="split">
        <ol className="rail" ref={rail} aria-label="Teams">
          {data.teams.map((x) => (
            <li key={x.team}>
              <button aria-pressed={x.team === team} onClick={() => pick(x.team)}>
                <Plate year={year} team={x.team} /><span>{x.drivers.join(" · ")}</span><b>{x.gap === undefined ? "too few" : Math.abs(x.gap).toFixed(2)}</b>
              </button>
            </li>
          ))}
        </ol>
        <div className="stage">
          {t.pace && (
            <div className={disagree(t) ? "two odd" : "two"}>
              <div><span>On {t.laps} shared {t.laps === 1 ? "lap" : "laps"}</span><b>{t.gap === undefined ? "Too few" : `${last(t.gap > 0 ? a : b)} by ${secs(t.gap)}`}</b></div>
              <div><span>True race pace, {t.pace.laps[0]} and {t.pace.laps[1]} laps</span><b>{Math.abs(t.pace.gap) < 0.05 ? "Level" : `${last(t.pace.gap > 0 ? a : b)} by ${secs(t.pace.gap)}`}</b></div>
              {disagree(t) && <p>These two disagree. True race pace takes out tyres, fuel and traffic, so it is the fairer one.</p>}
            </div>
          )}
          <div className="who">{side(a, colors.a, false, null)}{side(b, colors.b, true, colors.name)}</div>
          <canvas ref={canvas} className="plan" role="img" aria-label={`The ${race.event} circuit as raced in ${circuit.year}. Each corner has the colour of the teammate who was faster there.`}
            onPointerMove={(e) => { const p = view.current?.near(e.clientX, e.clientY); look(p === null || p === undefined || !t.corners ? null : (t.corners[data.edges.findIndex((x) => x > p) - 1]?.name ?? null)); }}
            onPointerLeave={() => look(null)} />
          {t.corners && (
            <>
              <p className="cap" aria-live="polite">{at ? `Turn ${at.name}: ${Math.abs(at.gap) < 0.005 ? "level" : `${last(at.gap > 0 ? a : b)} faster by ${secs(at.gap)}`}. Slowest speed ${Math.round(at.a)} and ${Math.round(at.b)} km/h.` : `Seconds gained around each corner. Up is ${last(a)}, down is ${last(b)}.`}</p>
              <div className="ribbon" key={team}>
                {t.corners.map((c, i, all) => (
                  <button key={c.name} style={{ "--wait": `${Math.round((LAP * i) / all.length)}ms` } as React.CSSProperties} aria-pressed={spot === c.name} aria-label={`Turn ${c.name}: ${Math.abs(c.gap) < 0.005 ? "level" : `${last(c.gap > 0 ? a : b)} faster by ${secs(c.gap)}`}`}
                    onPointerEnter={() => look(c.name)} onFocus={() => look(c.name)} onClick={() => look(c.name)}>
                    <i style={{ height: `${(Math.abs(c.gap) / most) * 44}%`, [c.gap > 0 ? "bottom" : "top"]: "50%", background: colorOf(c.gap) }} />
                    <span>{c.name}</span>
                  </button>
                ))}
              </div>
            </>
          )}
          {!t.corners && <p className="none" style={{ color: onBlack(main) }}>Too few shared laps for a fair comparison.</p>}
        </div>
      </div>
    </Feature>
  );
}
