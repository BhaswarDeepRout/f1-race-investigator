import { useMemo, useState } from "react";
import { teamOf } from "../lib/grid";
import { oddSay, raceOf } from "../lib/races";
import { changeSay, changeWarn, dayBefore, partsSay, way, type Upgrades } from "../lib/season";
import { signed } from "../lib/say";
import type { Runner } from "../lib/trackview";
import { onBlack } from "../lib/color";
import { useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { SeasonChart, Teams, useTeam } from "../ui/Season";
import { useTrack } from "../ui/useTrack";

const TITLE = "Did a team's pace change?", LAPS = 10;
export default function UpgradeTracker({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Upgrades>(shown && `races/${shown.race.id}-upgrades.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Upgrades; query: URLSearchParams }) {
  const { year } = race, names = Object.keys(data.teams).sort((a, b) => Number(data.teams[b].reported ?? false) - Number(data.teams[a].reported ?? false) || a.localeCompare(b)), [team, pick] = useTeam(people, names, query.get("t"));
  const here = data.days.findIndex((d) => d.here), [i, look] = useState(here), t = data.teams[team], c = t.reported ? t.change : null, found = names.filter((n) => data.teams[n].reported);
  const lead = c ? Math.min(0.45, (Math.abs(c.size) / 100) * LAPS) : 0;
  const cars = useMemo<Runner[]>(() => { const p = [...people.values()].find((x) => x.team === team); if (!p) return []; const car = { from: 0.02, code: p.code, team: teamOf(year, team), second: false };
    return c ? [{ ...car, code: "1ST HALF", ghost: true, at: c.size < 0 ? 0.02 : 0.02 + lead }, { ...car, code: "2ND HALF", ghost: false, at: c.size < 0 ? 0.02 + lead : 0.02 }] : [{ ...car, ghost: false, at: 0.02 }]; }, [people, team, year, c, lead]);
  const pieces = useMemo(() => (c ? [{ from: 0.02, to: 0.02 + lead, color: "#ff3b2e", wide: 9 }] : []), [c, lead]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: team });
  const end = data.days.length - 1, before = c ? dayBefore(t.pace, c.at) : 0, metres = Math.round((lead * circuit.length) / 10) * 10;
  return (
    <Feature id="upgrades" race={race.id} title={TITLE} say={changeSay(data, team)} warn={changeWarn(data) ?? oddSay("upgrades", raceOf(race.id))}
      facts={[{ value: found.length, label: `Teams of ${year} with a change that stands out` }, { value: c ? `${signed(c.size)}%` : "–", label: c ? `Of a lap: ${team}, second half of the season against the first` : `${team}: no change stands out` },
        { value: c && typeof c.qualifying === "number" ? `${signed(c.qualifying)}%` : "–", label: "The same comparison in qualifying, which the page does not use" }, { value: t.parts[here]?.length ?? "–", label: `Kinds of part ${team} declared for this weekend` }]}
      notes={<details>
        <summary>How a change is found, and all declared parts of {team}</summary>
        <div>
          <p>Every race gives one figure: the team's true race pace against the middle team, in percent of the lap time. What this kind of circuit usually changes for the team is taken out first. Races with rain are left out. The whole season is used, also the races after this weekend.</p>
          <p>Then every way to split the season is tried, with at least {data.least} races on each side. A change is only reported when at most {Math.round(100 * data.sure)}% of random orders of the same races show one as clear. With {names.length} teams, a season still brings a false one now and then.</p>
          <p>A pace against others also changes when the others change. And the race after which it changed could not be found: the clearest race explained qualifying no better than simply taking the middle of the season. So the page compares the two halves of the season and names no race. It never says that a part caused a change.</p>
          <p>The parts are what the team itself declared to the FIA for each weekend. Many are made for one kind of circuit only. The team's own explanations are in the documents:</p>
          <ul>{data.days.map((d, k) => <li key={d.event}>{data.links[k] ? <a href={data.links[k]!}>{partsSay(data, team, k)}</a> : partsSay(data, team, k)}</li>)}</ul>
        </div>
      </details>}>
      <div className="split">
        <Teams year={year} teams={names} team={team} pick={pick} note={(n) => (data.teams[n].reported ? way(data.teams[n].change!.size) : "")} />
        <div className="stage">
          <SeasonChart days={data.days} at={here} chosen={i} choose={look} pause={null} lines={[{ name: team, color: onBlack(teamOf(year, team).main), values: t.pace, strong: true }]}
            steps={c ? [{ from: t.pace.findIndex((v) => v !== null), to: before, value: c.before }, { from: c.at, to: end, value: c.after }] : undefined} dots={t.parts.flatMap((p, k) => (p?.length ? [{ i: k, many: p.length }] : []))} label={`${team}, race by race in ${year}. ${changeSay(data, team)}`} />
          <p className="cap">Every dot is a dry race of {year}. The red line is this weekend, blue marks rain, and a white mark at the bottom means new parts were declared.{c ? " Dashed lines are the averages of the two halves of the season." : ""}</p>
          <div className="picked with-steps"><button className="step" onClick={() => look(Math.max(0, i - 1))} disabled={i === 0} aria-label="Race before">‹</button><button className="step" onClick={() => look(Math.min(end, i + 1))} disabled={i === end} aria-label="Next race">›</button><span aria-live="polite">{data.links[i] ? <a href={data.links[i]!}>{partsSay(data, team, i)}</a> : partsSay(data, team, i)}</span></div>
          <canvas ref={canvas} className="plan" role="img" aria-label={c ? `The circuit with the car of the first and of the second half of the season, ${metres} metres apart` : "The circuit"} />
          <p className="cap">{c ? `What it would mean on this circuit: after ${LAPS} laps, the car of the second half is about ${metres} metres ${c.size < 0 ? "ahead of" : "behind"} the car of the first half.` : "No change stands out, so there is nothing to compare on the circuit."}</p>
        </div>
      </div>
    </Feature>
  );
}
