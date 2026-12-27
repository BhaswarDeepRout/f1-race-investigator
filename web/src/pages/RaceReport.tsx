import { Fragment, useEffect, useMemo, useRef, useState } from "react";
import type { ReportFile, Sentence } from "../lib/ask";
import { nameOfPage } from "../lib/ask";
import { teamOf } from "../lib/grid";
import type { Page as PageId } from "../lib/links";
import { PARTS, textOf } from "../lib/round";
import { featureLink, replayLink } from "../lib/route";
import type { Runner } from "../lib/trackview";
import { useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "What happened in this race?";
export default function RaceReport({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<ReportFile>(shown && `races/${shown.race.id}-report.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data }: Shown & { data: ReportFile }) {
  const { year } = race, all = data.sentences, [at, look] = useState(0), list = useRef<HTMLDivElement>(null), r = data.record;
  // The map follows the story: the sentence that is nearest to the reading line is the one on the map.
  useEffect(() => {
    let frame = 0;
    const read = () => {
      frame = 0;
      const line = innerHeight * (innerWidth < 1101 ? 0.62 : 0.42), ps = [...(list.current?.querySelectorAll<HTMLElement>("[data-i]") ?? [])];
      let best = 0, near = Infinity;
      for (const p of ps) { const b = p.getBoundingClientRect(), d = Math.abs((b.top + b.bottom) / 2 - line); if (d < near) { near = d; best = Number(p.dataset.i); } }
      if (ps.length) look(best);
    };
    const later = () => { frame ||= requestAnimationFrame(read); };
    addEventListener("scroll", later, { passive: true });
    addEventListener("resize", later);
    return () => { cancelAnimationFrame(frame); removeEventListener("scroll", later); removeEventListener("resize", later); };
  }, []);
  // A sentence without a moment keeps the last moment on the map.
  const moment = useMemo(() => { for (let i = at; i >= 0; i--) if (all[i].spots.length) return all[i]; return all.find((s) => s.spots.length) ?? null; }, [all, at]);
  const cars = useMemo<Runner[]>(() => (moment?.spots ?? []).flatMap(([c, x]) => { const who = people.get(c); return who ? [{ code: c, team: teamOf(year, who.team), second: who.second, ghost: false, at: Math.min(0.999, x) }] : []; }), [moment, people, year]);
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, nothing, none, [70, 40], cars), slots = all.reduce((n, s) => n + s.facts.length, 0), pages = [...new Set(all.map((s) => s.page).filter(Boolean))].length;
  return (
    <Feature id="report" race={race.id} title={TITLE} say={`${textOf(all[0])} ${textOf(all[1])} This report has ${all.length} sentences, and every number in them comes from a saved result.`}
      facts={[{ value: `${r.laps}`, label: r.laps < r.planned ? `Laps, of ${r.planned} planned` : "Laps" }, { value: all.length, label: "Sentences" }, { value: slots, label: "Numbers, names and laps traced to a saved result" }, { value: pages, label: "Other pages of this app that it quotes" }]}
      notes={<details>
        <summary>Where every number and name comes from</summary>
        <div>
          <p>Each sentence is a fixed pattern with gaps. A test reads every value again from the file and place named here, and fails if one differs. "record" is our own record of the race: results from F1DB, and laps, tyres and flags from the official timing.</p>
          <table>
            <thead><tr><th scope="col">Shown</th><th scope="col">File</th><th scope="col">Place in it</th></tr></thead>
            <tbody>{all.map((s, i) => <Fragment key={i}>{s.facts.map((f, k) => <tr key={k}><th scope="row">{f.v}</th><td>{f.file}</td><td className="path">{f.at}</td></tr>)}</Fragment>)}</tbody>
          </table>
        </div>
      </details>}>
      <div className="chase story">
        <div className="seen"><canvas ref={canvas} className="plan" role="img" aria-label={moment ? `The circuit at this moment: ${moment.spots.map(([c]) => c).join(", ")}` : "The circuit"} />
          <p className="lap" aria-hidden="true">{moment?.lap ? <>Lap {moment.lap}<small>/{r.laps}</small></> : null}</p></div>
        <div className="told" ref={list}>{PARTS.map(([id, name]) => { const rows = all.map((s, i) => [s, i] as const).filter(([s]) => s.part === id); return rows.length > 0 && (
          <section key={id}><h2 className="sub">{name}</h2>{rows.map(([s, i]) => <Line key={i} s={s} i={i} on={i === at} race={race.id} />)}</section>
        ); })}</div>
      </div>
    </Feature>
  );
}
/** One sentence, its link to the moment in the replay, and the state of the page it quotes. */
function Line({ s, i, on, race }: { s: Sentence; i: number; on: boolean; race: string }) {
  const from = s.page ? nameOfPage(s.page as PageId) : null, of = (s.spots[0]?.[0] ?? s.who) || null;
  return (
    <div className={on ? "tell on" : "tell"} data-i={i}>
      <p>{textOf(s)}</p>
      {(s.lap || from) && <p className="cap">{from && <><a href={featureLink(s.page!, race)}>{from.name}</a>, its check: <b className={from.state === "passed" ? "" : "bad"}>{from.state}</b>{s.lap ? ". " : ""}</>}{s.lap && <a href={replayLink(race, of ? { lap: s.lap, d: of } : { lap: s.lap })}>Watch lap {s.lap}</a>}</p>}
    </div>
  );
}
