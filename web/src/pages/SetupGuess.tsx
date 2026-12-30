import { useEffect, useMemo, useState } from "react";
import { teamOf } from "../lib/grid";
import { corner, fastest, setupSay, speedOf, type Setup, type Where } from "../lib/season";
import { signed } from "../lib/say";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Plate, useData } from "../ui/bits";
import { SeeOne } from "../ui/RacePicker";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTeam } from "../ui/Season";
import { useTrack } from "../ui/useTrack";

const TITLE = "Who is fast on the straights, and who in corners?", COLOR: Record<string, string> = { slow: "#d00700", fast: "#ff9c92", straight: "#f7f5f4" };
export default function SetupGuess({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Setup>(shown && `races/${shown.race.id}-setup.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Setup; query: URLSearchParams }) {
  const { year } = race, { motion } = useSettings(), [where, show] = useState<Where>(motion ? "corner" : "straight"), names = Object.keys(data.teams), order = fastest(data, where), every = [...new Set([...people.values()].map((p) => p.team))], [team, pick] = useTeam(people, names.length ? fastest(data, "straight") : every, query.get("t"));
  const t = data.teams[team];
  useEffect(() => { if (!motion) return; const k = setTimeout(() => show("straight"), 900); return () => clearTimeout(k); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const most = Math.max(1, ...names.flatMap((n) => [data.teams[n].straight, corner(data.teams[n])].map(Math.abs))), X = (v: number) => 50 + (v / most) * 42;
  const cars = useMemo<Runner[]>(() => { const p = [...people.values()].find((x) => x.team === team); return p ? [{ code: p.code, team: teamOf(year, team), second: false, ghost: false, at: 0.02 }] : []; }, [people, team, year]);
  const pieces = useMemo(() => data.sections.map((s) => ({ from: s.start, to: s.end, color: COLOR[s.kind], wide: 8 })), [data]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: team });
  return (
    <Feature id="setup" race={race.id} title={TITLE} say={setupSay(data, team)}
      facts={[{ value: t ? `${signed(t.straight, 1)}` : "–", label: "km/h on the straights, against the middle team" }, { value: t && t.slow !== null ? signed(t.slow, 1) : "–", label: "km/h in slow corners" }, { value: t && t.fast !== null ? signed(t.fast, 1) : "–", label: t && t.fast === null ? "No fast corners measured here" : "km/h in fast corners" }, { value: t ? t.laps : "–", label: `Laps on a clear road by ${team}` }]}
      notes={<details>
        <summary>How the speeds are measured, and why they show no set-up</summary>
        <div>
          <p>The speed on the straights and the speed in slow and fast corners are measured on clean race laps on a clear road, and compared with the middle team. A team needs {data.least} such laps.</p>
          <p>The speed on the straights is read in the fastest twentieth of the lap only, not on every straight. In corners it is read within about 20 metres of the slowest point.</p>
          <p>This page used to turn the two speeds into one guess: a lean towards speed or towards grip. Against official times from qualifying, that guess said no more than the speed on the straights alone, over all seasons since 2018. So the guess is gone, and the two speeds stand side by side.</p>
          <p>More wing gives grip and costs speed on the straights. But a strong engine, a car with little drag or a car with a lot of grip looks the same here. Teams do not publish their set-up, so nobody outside can check one directly.</p>
          <p>The speed trap of the FIA is not used here. It is what the speeds are checked against.</p>
          {names.length > 0 && <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Straights</th><th scope="col">Slow corners</th><th scope="col">Fast corners</th></tr></thead>
            <tbody>{fastest(data, "straight").map((n) => { const q = data.teams[n]; return <tr key={n}><th scope="row">{n}</th><td>{signed(q.straight, 1)}</td><td>{q.slow === null ? "–" : signed(q.slow, 1)}</td><td>{q.fast === null ? "–" : signed(q.fast, 1)}</td></tr>; })}</tbody>
          </table>}
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan" role="img" aria-label="The circuit. White is the fastest twentieth of the lap, dark red the middle of slow corners, light red the middle of fast corners" />
          <p className="cap">Only the coloured parts are measured: in white the fastest twentieth of the lap, in dark red the middle of slow corners{data.sections.some((s) => s.kind === "fast") ? ", in light red the middle of fast corners" : ""}.</p>
          {t && <p className="picked">{team}: {signed(t.straight, 1)} km/h on straights and {signed(corner(t), 1)} km/h in corners.</p>}
        </div>
        <div className="bars lean">
          {names.length ? <>
            <div className="zoom" role="group" aria-label="Which speed"><button aria-pressed={where === "straight"} onClick={() => show("straight")}>On the straights</button><button aria-pressed={where === "corner"} onClick={() => show("corner")}>In corners</button></div>
            <p className="ends"><span>Slower</span><span>Faster</span></p>
            <ol style={{ height: names.length * 42 }}>
              {names.map((n) => { const v = speedOf(data.teams[n], where); return <li key={n} style={{ transform: `translateY(${order.indexOf(n) * 100}%)` }}><button aria-pressed={n === team} onClick={() => pick(n)} aria-label={`${n}: ${signed(v, 1)} km/h`}><span className="scale"><span style={{ left: `${X(v)}%` }}><Plate year={year} team={n} /></span></span><b>{signed(v, 1)}</b></button></li>; })}
            </ol>
            <p className="cap">Km/h against the middle team, measured on clean race laps. Not a set-up.</p>
          </> : <div className="none-here"><p className="none">Nothing to compare in the rain.</p><p className="cap"><SeeOne page="setup" race={race.id} /></p></div>}
        </div>
      </div>
    </Feature>
  );
}
