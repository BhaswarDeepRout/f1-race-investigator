import { useEffect, useMemo, useState } from "react";
import { onBlack } from "../lib/color";
import { teamOf } from "../lib/grid";
import { growthSay, growthWarn, middle, orderAfter, type Development } from "../lib/season";
import { oddSay, raceOf } from "../lib/races";
import { ordinal, signed } from "../lib/say";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { SeasonChart, useTeam } from "../ui/Season";
import { useTrack } from "../ui/useTrack";

const TITLE = "Who got quicker over the season?", LAPS = 10;
export default function DevelopmentRace({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Development>(shown && `races/${shown.race.id}-development.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Development; query: URLSearchParams }) {
  const { year } = race, end = data.days.length - 1, here = data.days.findIndex((d) => d.here), first = data.days.findIndex((_, i) => Object.values(data.teams).some((t) => t.form[i] !== null));
  const names = orderAfter(data, end), [team, pick] = useTeam(people, names, query.get("t")), [i, go] = useState(here), [running, run] = useState(false), { motion } = useSettings(), t = data.teams[team];
  useEffect(() => { if (!running) return; if (i >= end) { run(false); return; } const k = setTimeout(() => go(i + 1), motion ? 800 : 300); return () => clearTimeout(k); }, [running, i, end, motion]);
  const order = orderAfter(data, i), form = (n: string) => data.teams[n].form[i], most = Math.max(...names.flatMap((n) => data.teams[n].form.map((v) => Math.abs(v ?? 0)))), X = (v: number) => 50 + (v / most) * 48;
  const cars = useMemo<Runner[]>(() => { const best = order[0], a = form(best), b = form(team), out = (n: string, at: number): Runner[] => { const p = [...people.values()].find((x) => x.team === n); return p ? [{ code: teamOf(year, n).code, team: teamOf(year, n), second: false, ghost: false, from: 0.02, at }] : []; };
    if (a === null || b === null) return []; return best === team ? out(team, 0.99) : [...out(best, 0.99), ...out(team, 0.99 - Math.min(0.9, ((b - a) / 100) * LAPS))]; }, [i, team, data, people, year]); // eslint-disable-line react-hooks/exhaustive-deps
  const pieces = useMemo(() => (cars.length === 2 ? [{ from: cars[1].at, to: cars[0].at, color: "#ff3b2e", wide: 9 }] : []), [cars]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: team, ms: 1000 });
  const found = names.filter((n) => data.teams[n].reported), at = order.indexOf(team) + 1, start = orderAfter(data, first).indexOf(team) + 1;
  return (
    <Feature id="development" race={race.id} title={TITLE} say={growthSay(data, team)} warn={growthWarn(data) ?? oddSay("development", raceOf(race.id))}
      facts={[{ value: t.trend === null ? "–" : `${signed(t.trend)}%`, label: `Of a lap: ${team} over the season${t.reported ? "" : ", not clear"}` }, { value: `${ordinal(start)} → ${ordinal(names.indexOf(team) + 1)}`, label: `${team} in recent form, first race and last` },
        { value: t.qualifying === null ? "–" : `${signed(t.qualifying)}%`, label: "The same trend in qualifying alone" }, { value: found.length, label: `Teams of ${year} with a clear trend` }]}
      notes={<details>
        <summary>How it is worked out, and all teams as a table</summary>
        <div>
          <p>Every dry race gives one figure for each team: its true race pace against the middle team, in percent of the lap time. Recent form is the average so far, in which a race {data.half} races ago counts half{raceOf(race.id)?.untimed ? "" : `, and ${Math.round(100 * data.quali)}% of it comes from the qualifyings in the same way`}. It foretells the next race a little better than a plain average does. The whole season is used, also the races after this weekend.</p>
          <p>The trend is a straight line through the races of the season, without what the kind of circuit usually changes for the team. It is only called clear when at most {Math.round(100 * data.sure)}% of random orders of the same races have one as steep. Everything is measured against the middle team, so a team that stands still goes backwards when the others improve.</p>
          <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Trend</th><th scope="col">In random orders</th><th scope="col">In qualifying</th><th scope="col">Dry races</th></tr></thead>
            <tbody>{names.map((n) => { const q = data.teams[n]; return <tr key={n}><th scope="row">{n}</th><td>{q.trend === null ? "–" : `${signed(q.trend)}%`}</td><td>{q.chance === null ? "–" : `${(100 * q.chance).toFixed(1)}%`}</td><td>{q.qualifying === null ? "–" : `${signed(q.qualifying)}%`}</td><td>{q.races}</td></tr>; })}</tbody>
          </table>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <SeasonChart days={data.days} at={here} chosen={i} pause={null} label={`Recent form of all teams in ${year}. ${growthSay(data, team)}`} lines={[...names.filter((n) => n !== team), team].map((n) => ({ name: n, color: onBlack(teamOf(year, n).main), values: data.teams[n].form, strong: n === team }))} />
          <label className="gapline lap-slider"><span className="hide">Race of the season</span><input type="range" min={first + 1} max={end + 1} value={i + 1} onChange={(e) => { run(false); go(Number(e.target.value) - 1); }} aria-valuetext={data.days[i].name} /></label>
          <p className="cap">Recent form after every race of {year}. The thick line is {team}. The red line is this weekend, and blue marks rain.</p>
          <canvas ref={canvas} className="plan" role="img" aria-label={`The circuit with ${order[0]} and ${team} after ${LAPS} laps at this form`} />
          <p className="cap">{order[0]}{order[0] === team ? " has the best recent form here." : ` and ${team} after ${LAPS} laps at the form they had then.`}</p>
        </div>
        <div className="bars">
          <div className="who"><h3 className="sub">After {data.days[i].name}</h3><button className="b dark" onClick={() => { if (!running && i >= end) go(first); run(!running); }}>{running ? "Stop" : "Play the season"}</button></div>
          <p className="cap">Percent of a lap against the middle team. Left is quicker. {team} is {ordinal(at)}.</p>
          <ol style={{ height: names.length * 42 }}>
            {names.map((n) => { const v = form(n); return <li key={n} style={{ transform: `translateY(${order.indexOf(n) * 100}%)` }}><button aria-pressed={n === team} onClick={() => pick(n)} aria-label={`${n}: ${v === null ? "no race yet" : middle(v)}`}>
              <Plate year={year} team={n} /><span className="axis">{v !== null && <i style={{ left: `${Math.min(50, X(v))}%`, width: `${Math.abs(X(v) - 50)}%`, background: n === team ? "#fff" : "#ff3b2e" }} />}</span><b>{v === null ? "–" : signed(v)}</b><small>{data.teams[n].reported ? "clear" : ""}</small>
            </button></li>; })}
          </ol>
          <p className="cap">"Clear" marks a trend over the whole season that stands out from the usual ups and downs.</p>
        </div>
      </div>
    </Feature>
  );
}
