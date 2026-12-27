import { useEffect, useMemo, useState } from "react";
import { teamOf } from "../lib/grid";
import { corner, leaning, setupSay, type Setup } from "../lib/season";
import { signed } from "../lib/say";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTeam } from "../ui/Season";
import { useTrack } from "../ui/useTrack";

const TITLE = "Straight-line speed or grip?", COLOR: Record<string, string> = { slow: "#d00700", fast: "#ff9c92", straight: "#f7f5f4" };
export default function SetupGuess({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Setup>(shown && `races/${shown.race.id}-setup.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Setup; query: URLSearchParams }) {
  const { year } = race, { motion } = useSettings(), names = Object.keys(data.teams).sort((a, b) => data.teams[b].guess - data.teams[a].guess), every = [...new Set([...people.values()].map((p) => p.team))], [team, pick] = useTeam(people, names.length ? names : every, query.get("t"));
  const [now, show] = useState(!motion), t = data.teams[team], usual = names.some((n) => data.teams[n].usual !== null);
  useEffect(() => { if (!motion) return; const k = setTimeout(() => show(true), 900); return () => clearTimeout(k); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const most = Math.max(1, ...names.flatMap((n) => [data.teams[n].guess, data.teams[n].usual ?? 0].map(Math.abs))), X = (v: number) => 50 + (v / most) * 42;
  const cars = useMemo<Runner[]>(() => { const p = [...people.values()].find((x) => x.team === team); return p ? [{ code: p.code, team: teamOf(year, team), second: false, ghost: false, at: 0.02 }] : []; }, [people, team, year]);
  const pieces = useMemo(() => data.sections.map((s) => ({ from: s.start, to: s.end, color: COLOR[s.kind], wide: 8 })), [data]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars);
  return (
    <Feature id="setup" race={race.id} title={TITLE} say={setupSay(data, team)}
      facts={[{ value: t ? `${signed(t.straight, 1)}` : "–", label: "km/h on the straights, against the middle team" }, { value: t && t.slow !== null ? signed(t.slow, 1) : "–", label: "km/h in slow corners" }, { value: t && t.fast !== null ? signed(t.fast, 1) : "–", label: t && t.fast === null ? "No fast corners measured here" : "km/h in fast corners" }, { value: t ? t.laps : "–", label: `Laps on a clear road by ${team}` }]}
      notes={<details>
        <summary>How the guess is made, and why it is only a guess</summary>
        <div>
          <p>The speed on the straights and the speed in slow and fast corners are measured on clean race laps on a clear road, and compared with the middle team. Both are divided by how much teams usually differ. The guess is the first minus the second. A team needs {data.least} such laps.</p>
          <p>The speed on the straights is read in the fastest twentieth of the lap only, not on every straight. In corners it is read within about 20 metres of the slowest point.</p>
          <p>On its own, the speed on the straights agrees with the official speed trap better than the guess does. So the guess adds nothing that could be confirmed, and only the straight-line speed is supported. Both speeds stay on this page, because they are measured.</p>
          <p>More wing gives grip and costs speed on the straights. But a strong engine, a car with little drag or a car with a lot of grip looks the same here. Teams do not publish their set-up, so nobody outside can check a guess directly.</p>
          <p>The speed trap of the FIA is not used here. It is what the guess is checked against.</p>
          {names.length > 0 && <table>
            <thead><tr><th scope="col">Team</th><th scope="col">Guess</th><th scope="col">Usual</th><th scope="col">Straights</th><th scope="col">Slow corners</th><th scope="col">Fast corners</th></tr></thead>
            <tbody>{names.map((n) => { const q = data.teams[n]; return <tr key={n}><th scope="row">{n}</th><td>{signed(q.guess, 1)}</td><td>{q.usual === null ? "–" : signed(q.usual, 1)}</td><td>{signed(q.straight, 1)}</td><td>{q.slow === null ? "–" : signed(q.slow, 1)}</td><td>{q.fast === null ? "–" : signed(q.fast, 1)}</td></tr>; })}</tbody>
          </table>}
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan" role="img" aria-label="The circuit. White is the fastest twentieth of the lap, dark red the middle of slow corners, light red the middle of fast corners" />
          <p className="cap">Only the coloured parts are measured: in white the fastest twentieth of the lap, in dark red the middle of slow corners{data.sections.some((s) => s.kind === "fast") ? ", in light red the middle of fast corners" : ""}.</p>
          {t && <p className="picked">{team}: {Math.abs(t.guess) < 0.5 ? "no clear lean" : `towards ${leaning(t.guess)}`}, with {signed(t.straight, 1)} km/h on straights and {signed(corner(t), 1)} km/h in corners.</p>}
        </div>
        <div className="bars lean">
          {names.length ? <>
            {usual && <div className="zoom" role="group" aria-label="Which guess"><button aria-pressed={!now} onClick={() => show(false)}>Usual this season</button><button aria-pressed={now} onClick={() => show(true)}>This race</button></div>}
            <p className="ends"><span>Grip in corners</span><span>Straight-line speed</span></p>
            <ol style={{ height: names.length * 42 }}>
              {names.map((n, i) => { const q = data.teams[n], v = now ? q.guess : q.usual; return <li key={n} style={{ transform: `translateY(${i * 100}%)` }}><button aria-pressed={n === team} onClick={() => pick(n)} aria-label={`${n}: ${v === null ? "no usual yet" : `${signed(v, 1)}, ${leaning(v)}`}`}><span className="scale">{v !== null && <span style={{ left: `${X(v)}%` }}><Plate year={year} team={n} /></span>}</span><b>{v === null ? "–" : signed(v, 1)}</b></button></li>; })}
            </ol>
            <p className="cap">A guess from speeds in the race, not a published set-up. 1 is the usual difference between teams.</p>
          </> : <div className="none-here"><p className="none">No guess in the rain.</p><p className="cap">Choose Abu Dhabi or Monaco 2025 to see one.</p></div>}
        </div>
      </div>
    </Feature>
  );
}
