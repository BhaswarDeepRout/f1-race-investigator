import { useEffect, useState } from "react";
import type { Stewards as Data } from "../lib/data";
import { offence, outcome, stewardSay, steps, unclear, verdict, where, whoSay, cap } from "../lib/cases";
import { personOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { useSettings } from "../lib/settings";
import { Helmet, Plate, useData } from "../ui/bits";
import { CaseList, CaseMap } from "../ui/Case";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { firstOf } from "../ui/Pick";
import { useShows } from "../ui/shows";

const TITLE = "Penalty or not?";
export default function Stewards({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Data>(shown && `races/${shown.race.id}-stewards.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} begin={Number(query.get("i"))} /> : <Loading race={race} title={TITLE} />;
}

/** The link to the decision, with a plain word about where it leads. */
export const Source = ({ link, official, penalty }: { link?: string; official?: boolean; penalty: boolean }) =>
  link ? <a href={link} target="_blank" rel="noreferrer">{official ? "The FIA document" : "A copy of the FIA document"}</a> : <span className="quiet">{penalty ? "Announced by race control, no document linked" : "Closed by race control, so there is no document"}</span>;

function Page({ race, circuit, people, data, begin }: Shown & { data: Data; begin: number }) {
  // The weekend opens with a two-car incident, because that is what fans argue about.
  const first = firstOf(data.cases, (c) => c.cars.map((x) => x.code), (c) => c.cars.length === 2 && !!c.turn), start = data.cases[begin] && begin ? begin : first;
  const [at, pick] = useState(start), [said, say] = useState<string | null>(null), [open, show] = useState(0);
  useShows((data.cases[at]?.cars ?? []).map((x) => x.code), data.cases.flatMap((c) => c.cars.map((x) => x.code)));
  const { motion } = useSettings(), c = data.cases[at], all = steps(c, data), last = (x: string) => personOf(race.year, x).last, done = said !== null && open > all.length;
  useEffect(() => {
    if (said === null || open > all.length) return;
    const t = setTimeout(() => show(open + 1), motion ? (open ? 650 : 150) : 0);
    return () => clearTimeout(t);
  }, [said, open, all.length, motion]);
  const choose = (i: number) => { pick(i); say(null); show(0); };
  const v = verdict(c.chance, data.unsure);
  return (
    <Feature id="stewards" race={race.id} title={TITLE} say={stewardSay(c, data, last, done)}
      facts={[{ value: data.cases.length, label: "Noted incidents this weekend with a known outcome" }, { value: data.past, label: `Earlier incidents that the agent knows, from ${data.first} to ${data.before - 1}` },
        { value: `${Math.round(data.average * 100)}%`, label: "Of those ended in a penalty" }]}
      notes={<details>
        <summary>How the agent works, and what counts as a penalty</summary>
        <div>
          <p>A drive-through, seconds, places on the grid, a fine, a reprimand and a warning all count as a penalty here. "No further action" does not.</p>
          <p>The chance is the share of earlier incidents for the same offence that ended in a penalty. An offence with few cases is pulled towards the average, as if it had {data.hold} average cases more. Between 40% and 60% the agent says that there is not enough evidence. Two learned models with more details of the note were tried, and neither was reliably better.</p>
          <p>Incidents whose note already tells the outcome are left out. The app does not know what the stewards saw or heard, shows no text from their documents, and does not guess their reasons.</p>
        </div>
      </details>}>
      <div className="split">
        <CaseList data={data} people={people} at={at} pick={choose} />
        <div className="stage">
          <div className="who">
            {c.cars.slice(0, 3).map((x) => x.code && people.get(x.code) && (
              <span className="duo" key={x.n}><Helmet who={people.get(x.code)!} number /><span><b>{last(x.code)}</b><br /><Plate year={race.year} team={people.get(x.code)!.team} /></span></span>
            ))}
            <p className="cap">{where(c)}<br /><b>{cap(offence(c.offence))}</b></p>
          </div>
          <CaseMap c={c} circuit={circuit} people={people} year={race.year} />
          {said === null ? (
            <div className="cta decide">
              <button className="b" onClick={() => say("penalty")}>Penalty</button><button className="b" onClick={() => say("no penalty")}>No penalty</button>
              <button className="b dark" onClick={() => say("")}>Just show me</button>
            </div>
          ) : (
            <div aria-live="polite">
              <ol className="steps">
                {all.slice(0, open).map((s, i) => (
                  <li key={s.title}>
                    <span className="n">{i + 1}</span>
                    <div><b>{s.title}</b><p>{s.text}</p></div>
                    {s.chance === null ? <span className="same">No change</span> : <span className="chance"><b>{Math.round(s.chance * 100)}%</b><i><em style={{ width: `${s.chance * 100}%` }} /></i></span>}
                  </li>
                ))}
              </ol>
              {done && (
                <div className="ends">
                  <div><span>The agent</span><b>{v === "penalty" ? "Penalty likely" : v === "no penalty" ? "Penalty unlikely" : "Not enough evidence"}</b><small>{Math.round(c.chance * 100)}% chance of a penalty</small></div>
                  {said && <div><span>You</span><b>{cap(said)}</b><small>{(said === "penalty") === c.penalty ? "Same as the stewards" : "The stewards decided otherwise"}</small></div>}
                  <div className="real"><span>The stewards</span><b>{cap(outcome(c))} {whoSay(c, last)}</b><small>{unclear(c) && "The source does not make clear which car got it. "}<Source {...c} /></small></div>
                </div>
              )}
              {done && c.t !== null && <p className="cta"><a className="b dark" href={replayLink(race.id, { t: Math.max(0, c.t - 30), ...(c.cars[0].code ? { d: c.cars[0].code } : {}) })}>Watch it in the replay</a></p>}
            </div>
          )}
        </div>
      </div>
    </Feature>
  );
}
