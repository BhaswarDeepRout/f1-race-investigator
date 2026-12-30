import { useState } from "react";
import type { Stewards as Data } from "../lib/data";
import { cap, consistencySay, offence, outcome, pastSay, unclear, where, whoSay } from "../lib/cases";
import { personOf } from "../lib/grid";
import { Helmet, useData } from "../ui/bits";
import { CaseList, CaseMap } from "../ui/Case";
import { useGlide } from "../ui/arrive";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { firstOf } from "../ui/Pick";
import { Source } from "./Stewards";
import { useShows } from "../ui/shows";

const TITLE = "Do similar incidents end the same way?";
export default function Consistency({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Data>(shown && `races/${shown.race.id}-stewards.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} begin={Number(query.get("i"))} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, begin }: Shown & { data: Data; begin: number }) {
  const first = firstOf(data.cases, (c) => c.cars.map((x) => x.code), (c) => c.cars.length === 2 && !!c.turn && c.similar.length === data.nearest);
  const [at, pick] = useState(data.cases[begin] && begin ? begin : first), c = data.cases[at], last = (x: string) => personOf(race.year, x).last;
  useShows((data.cases[at]?.cars ?? []).map((x) => x.code), data.cases.flatMap((c) => c.cars.map((x) => x.code)));
  const [by, sort] = useState<"close" | "end">("close"), past = c.similar.map((s, i) => ({ s, i })), shownPast = by === "close" ? past : [...past].sort((a, b) => Number(b.s.penalty === c.penalty) - Number(a.s.penalty === c.penalty) || a.i - b.i), list = useGlide<HTMLOListElement>(`${at}${by}`);
  const same = c.similar.filter((s) => s.penalty === c.penalty).length, all = c.older ? (c.penalty ? c.older_penalties : c.older - c.older_penalties) / c.older : null;
  const enough = data.cases.filter((x) => x.older >= 6), shared = enough.reduce((s, x) => s + x.similar.filter((q) => q.penalty === x.penalty).length, 0), of = enough.reduce((s, x) => s + x.similar.length, 0);
  return (
    <Feature id="consistency" race={race.id} title={TITLE} say={consistencySay(c, last)}
      facts={[{ value: `${same} of ${c.similar.length}`, label: "Similar older cases that ended like this one" }, { value: all === null ? "–" : `${Math.round(all * 100)}%`, label: `Of all ${c.older} older cases for this offence` },
        { value: of ? `${Math.round((shared / of) * 100)}%` : "–", label: "Similar cases with the same outcome, over the whole weekend" }]}
      notes={<details>
        <summary>What makes two incidents similar</summary>
        <div>
          <p>Only older incidents with the same offence are compared, never one from the same weekend. Closest are those in the same kind of session, with as many cars, on the first lap or not, at a named turn or not, and not long ago. When two cars have telemetry, how close they came, who was ahead and how fast they were counts as well.</p>
          <p>Two incidents that look alike in this data can still be very different on video. A case that ended differently is therefore no sign that anyone was wrong.</p>
        </div>
      </details>}>
      <div className="split">
        <CaseList data={data} people={people} at={at} pick={pick} />
        <div className="stage">
          <div className="who">
            <p className="cap"><b className="end">{cap(outcome(c))} {whoSay(c, last)}</b>{where(c)}. {cap(offence(c.offence))}. <Source {...c} /></p>
            <span className="heads big-heads">{c.cars.slice(0, 2).map((x) => x.code && people.get(x.code) && <Helmet key={x.n} who={people.get(x.code)!} number />)}</span>
          </div>
          <CaseMap c={c} circuit={circuit} people={people} year={race.year} />
          <h2 className="sub">The {c.similar.length || ""} most similar older cases</h2>
          {c.similar.length > 1 && <div className="zoom left" role="group" aria-label="Order of the cases"><button aria-pressed={by === "close"} onClick={() => sort("close")}>Closest first</button><button aria-pressed={by === "end"} onClick={() => sort("end")}>By outcome</button></div>}
          {c.similar.length ? (
            <ol className="past" key={at} ref={list}>
              {shownPast.map(({ s, i }) => (
                <li key={i} data-key={i} style={{ "--i": i } as React.CSSProperties} className={s.penalty === c.penalty ? "same" : "other"}>
                  <span className="n">{i + 1}</span>
                  <div><b>{pastSay(s)}</b><small>{where(s)}{s.seen ? ". Compared with telemetry" : ""}</small></div>
                  <div><b>{cap(outcome(s))} {whoSay(s)}</b><small>{s.penalty === c.penalty ? "Ended the same way" : "Ended differently"}. {unclear(s) && "It is not clear which car got it. "}<Source {...s} /></small></div>
                </li>
              ))}
            </ol>
          ) : <p className="none">No older case for this offence.</p>}
        </div>
      </div>
    </Feature>
  );
}
