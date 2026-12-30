import { useMemo, useState } from "react";
import type { Perfect } from "../lib/data";
import { gain, perfectSay } from "../lib/drivers";
import { lapTime } from "../lib/format";
import { personOf } from "../lib/grid";
import { secs } from "../lib/say";
import { Helmet, Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "How fast was the perfect lap?", PART = ["#ff9c92", "#ff3b2e", "#b30600"];
export default function PerfectLap({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Perfect>(shown && `races/${shown.race.id}-perfect.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Perfect; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, [session, choose] = useState<"Qualifying" | "Race">("Qualifying"), rows = data.sessions[session];
  const codes = [...people.keys()].filter((c) => Object.values(data.sessions).every((s) => s.some((b) => b.code === c)));
  const [code, pick] = useDriver(codes, query.get("d")), b = rows.find((x) => x.code === code)!, [p, q] = data.sectors;
  const pieces = useMemo(() => [[0, p], [p, q], [q, 1]].map(([from, to], i) => ({ from, to, color: PART[i], wide: 11 })), [p, q]), none = useMemo(() => new Set<string>(), []);
  const { canvas } = useTrack(circuit, pieces, none, undefined, undefined, { key: `${code}${session}`, way: "join", ms: 1000 });
  const real = [...rows].sort((x, y) => x.real - y.real), best = [...rows].sort((x, y) => x.perfect - y.perfect), most = Math.max(0.001, ...rows.map(gain));
  const place = (list: typeof rows) => list.findIndex((x) => x.code === code) + 1, first = best[0];
  return (
    <Feature id="perfect" race={race.id} title={TITLE} say={perfectSay(b, session, last, rows)}
      facts={[{ value: lapTime(b.perfect), label: `${last(code)}'s best sectors together, a best case` }, { value: lapTime(b.real), label: "Best lap that was really driven" }, { value: secs(gain(b), 3), label: "Between the two" },
        { value: `${place(real)} → ${place(best)}`, label: "Place by real laps, and by best sectors" }]}
      notes={<details>
        <summary>What counts, and what a best case means</summary>
        <div>
          <p>The sector times are official. All three come from the same driver in the same session, never from qualifying and the race together. A last sector that ends in the pit lane does not count, and neither does a first one that begins there, because the pit lane can be shorter than the track.</p>
          <p>Nobody can be sure that this lap was possible. A quick first sector can cost tyre grip for the last one, a tow helps on one lap only, and the track gets quicker or slower during a session.</p>
          <p>A lap that race control deleted still counts for its sectors, as on the FIA's own lists, and is marked. For the race, laps are not told apart by fuel or tyres.</p>
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={pick}>
          <div className="zoom" role="group" aria-label="Session">{(["Qualifying", "Race"] as const).map((s) => <button key={s} aria-pressed={s === session} onClick={() => choose(s)}>{s}</button>)}</div>
        </Pick>
        <div className="diagnose">
          <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label="The circuit with its three official sectors in different reds" /></div>
          <ol className="parts">
            {b.sectors.map((v, i) => (
              <li key={i} style={{ borderColor: PART[i] }}>
                <span>Sector {i + 1}</span><b>{v.toFixed(3)}</b>
                <small>Lap {b.laps[i]}{b.deleted[i] ? ", deleted by race control" : ""}. {Math.abs(b.real_sectors[i] - v) < 0.0005 ? "Also on the best real lap" : `${secs(b.real_sectors[i] - v, 3)} quicker than on the best real lap`}</small>
              </li>
            ))}
          </ol>
        </div>
        <h3 className="sub pad">Who left most behind in {session === "Race" ? "the race" : "qualifying"}?</h3>
        <ol className="left-over">
          {real.map((x, i) => (
            <li key={x.code}><button aria-pressed={x.code === code} disabled={!codes.includes(x.code)} onClick={() => pick(x.code)} aria-label={`${last(x.code)}: best lap ${lapTime(x.real)}, best sectors ${lapTime(x.perfect)}`}>
              <span className="n">{i + 1}</span>{people.get(x.code) ? <Helmet who={people.get(x.code)!} /> : <span />}<b>{x.code}</b>{people.get(x.code) ? <Plate year={year} team={people.get(x.code)!.team} /> : <span className="plate-gap" />}
              <span className="axis"><i style={{ left: 0, width: `${(gain(x) / most) * 100}%` }} /></span><small>{lapTime(x.real)}</small><b>{secs(gain(x), 3)}</b>
            </button></li>
          ))}
        </ol>
        <p className="cap pad">{first.code === real[0].code ? `${last(first.code)} is quickest either way.` : `${last(real[0].code)} had the quickest real lap, and ${last(first.code)} the quickest sectors together.`} The bars show the time between the best real lap and the best sectors.</p>
      </div>
    </Feature>
  );
}
