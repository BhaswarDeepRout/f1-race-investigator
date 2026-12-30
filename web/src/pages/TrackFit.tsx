import { useEffect, useState } from "react";
import { fitSay, fitWarn, middle, orderBy, pc, type By, type Fit } from "../lib/season";
import { ordinal, signed } from "../lib/say";
import { oddSay, raceOf } from "../lib/races";
import { useSettings } from "../lib/settings";
import { Plate, useData } from "../ui/bits";
import { Nothing } from "../ui/Nothing";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Morph, useTeam } from "../ui/Season";

type Before = { name: string; points: number[] };
const TITLE = "Who should be quick at this circuit?";
const KIND = [["full", "of the lap at full throttle"], ["slow", "of the lap in slow corners"], ["fast", "of the lap in fast corners"]] as const;
export default function TrackFit({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Fit>(shown && `races/${shown.race.id}-fit.json`), before = useData<Before>(shown && data && !data.few ? `races/${shown.race.id}-before.json` : null);
  if (shown && data?.few) return <Nothing key={shown.race.id} id="fit" title={TITLE} {...shown} word="Too early in the season." say={`The expected order comes from the dry races of the season before this one. It needs at least ${data.few.needed}, and there ${data.few.races === 1 ? "was" : "were"} ${data.few.races || "none"}.`} />;
  return shown && data && before ? <Page key={shown.race.id} {...shown} data={data} before={before} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, before, query }: Shown & { data: Fit; before: Before; query: URLSearchParams }) {
  const { motion } = useSettings(), [by, show] = useState<By>(motion ? "last" : "forecast"), here = by !== "last", [team, pick] = useTeam(people, orderBy(data, "forecast").map((t) => t.team), query.get("t"));
  useEffect(() => { if (!motion) return; const t = setTimeout(() => show("forecast"), 900); return () => clearTimeout(t); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const rows = orderBy(data, by), me = data.teams.find((t) => t.team === team)!, most = Math.max(...data.teams.flatMap((t) => [t.last, t.forecast, t.real ?? 0].map(Math.abs))), X = (v: number) => 50 + (v / most) * 48, kind = here ? data.here : data.previous, now = raceOf(race.id)?.place ?? race.event, untimed = !!raceOf(race.id)?.untimed;
  const place = orderBy(data, "forecast").indexOf(me) + 1, was = orderBy(data, "last").indexOf(me) + 1;
  return (
    <Feature id="fit" race={race.id} title={TITLE} say={fitSay(data, team, untimed, now)} warn={fitWarn(data) ?? oddSay("fit", raceOf(race.id))}
      facts={[{ value: ordinal(place), label: `${team}, expected here` }, { value: ordinal(was), label: `${team} in the last dry race, ${data.last_dry}` }, { value: me.real === null ? "–" : ordinal(orderBy(data, "real").indexOf(me) + 1), label: data.wet ? "It rained, so race pace cannot be compared" : `${team}'s race pace here` },
        { value: `${signed(me.suits)}%`, label: "What this kind of circuit would change for this team. Not used, because it made the forecast worse" }]}
      notes={<details>
        <summary>How it is worked out, and all teams as a table</summary>
        <div>
          <p>A team's pace is the average true race pace of its cars, with tyres, fuel and traffic taken out, in percent of the lap time against the middle team. The expected pace comes from this season's dry races before this one. A race {data.half} races ago counts half as much as the last one. {untimed ? "In other seasons a part of it comes from the qualifyings, in the same way." : `${Math.round(100 * data.quali)}% of it comes from the qualifyings, in the same way.`}</p>
          <p>The kind of circuit is the share of the lap at full throttle, in slow corners and in fast corners. {data.here ? `For this weekend it comes from the ${data.here.year} race here, so nothing from the weekend itself is used.` : "Nobody had raced on this circuit before, so for this weekend it was not known."} {data.uses_circuit ? "It is part of the expected pace." : "A version that also learns which kind of circuit each team likes was slightly worse on unseen races, so the expected pace does not use it. What it would change is shown in the last column."}</p>
          <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Last dry race</th><th scope="col">Season so far</th><th scope="col">Expected here</th><th scope="col">In the race</th><th scope="col">Circuit</th></tr></thead>
            <tbody>{orderBy(data, "forecast").map((t) => <tr key={t.team}><th scope="row">{t.team}</th>{[t.last, t.average, t.forecast, t.real, t.suits].map((v, i) => <td key={i}>{v === null ? "–" : signed(v)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <Morph from={before.points} to={circuit.points} arrived={here} label={`The outline of ${here ? now : data.previous.name}`} />
          <p className="cap where">{here ? (kind ? `${now} asks for this` : `${now}: nobody had raced on this circuit before, so its kind was not known`) : `${data.previous.name}, the race before`}</p>
          {kind && <div className="speeds three">{KIND.map(([k, w]) => <div key={k} style={{ borderColor: k === "full" ? "#f7f5f4" : k === "slow" ? "#b30600" : "#ff9c92" }}><b>{pc(100 * kind[k], 0)}</b><span>{w}</span></div>)}</div>}
          <p className="cap">{data.previous.name}: {KIND.map(([k]) => pc(100 * data.previous[k], 0)).join(", ")}.{data.here && ` ${data.here.name}: ${KIND.map(([k]) => pc(100 * data.here![k], 0)).join(", ")}.`}</p>
        </div>
        <div className="bars">
          <div className="zoom" role="group" aria-label="Order of the teams">
            <button aria-pressed={by === "last"} onClick={() => show("last")}>{data.last_dry}</button><button aria-pressed={by === "forecast"} onClick={() => show("forecast")}>Expected here</button>{!data.wet && <button aria-pressed={by === "real"} onClick={() => show("real")}>In the race</button>}
          </div>
          <p className="cap">Percent of a lap against the middle team. Left is quicker.</p>
          <ol style={{ height: rows.length * 42 }}>
            {data.teams.map((t) => { const v = t[by]; return <li key={t.team} style={{ transform: `translateY(${rows.indexOf(t) * 100}%)` }}><button aria-pressed={t.team === team} onClick={() => pick(t.team)} aria-label={`${t.team}: ${v === null ? "too few laps" : middle(v)}`}>
              <Plate year={race.year} team={t.team} /><span className="axis">{v !== null && <i style={{ left: `${Math.min(50, X(v))}%`, width: `${Math.abs(X(v) - 50)}%`, background: t.team === team ? "#fff" : "#ff3b2e" }} />}</span><b>{v === null ? "–" : signed(v)}</b><small>{ordinal(rows.indexOf(t) + 1)}</small>
            </button></li>; })}
          </ol>
        </div>
      </div>
    </Feature>
  );
}
