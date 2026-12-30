import { isSlowed } from "../lib/races";
import { useMemo, useState } from "react";
import { followingSay, TEAMS_ALIKE } from "../lib/chain";
import type { Following, Kind } from "../lib/data";
import { teamOf } from "../lib/grid";
import { secs, signed } from "../lib/say";
import { keep, recall } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Plate, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";
import { crewOf, useShows } from "../ui/shows";

const TITLE = "What does it cost to follow another car?";
const COLOR: Record<Kind, string> = { "slow corners": "#b30600", "medium corners": "#ff3b2e", "fast corners": "#ff9c92", straights: "#f7f5f4" };
export default function FollowingCar({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Following>(shown && `races/${shown.race.id}-following.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data }: Shown & { data: Following }) {
  const { year } = race, rows = Object.entries(data.teams).filter(([, t]) => t.close).sort((a, b) => a[1].close!.lost - b[1].close!.lost), names = [...new Set([...people.values()].map((p) => p.team))];
  const [team, choose] = useState<string>(() => { const t = people.get(recall("driver") ?? "")?.team; return t && data.teams[t]?.close ? t : (rows[0]?.[0] ?? names[0]); }), me = data.teams[team];
  useShows(crewOf(people, [team]), crewOf(people, rows.map(([t]) => t)));
  const pick = (t: string) => { choose(t); const d = [...people.values()].find((p) => p.team === t); if (d && people.get(recall("driver") ?? "")?.team !== t) keep("driver", d.code); };
  const speeds = data.speeds[team] ?? null, shown = speeds ?? data.all, most = Math.max(0.3, ...rows.map(([, t]) => Math.abs(t.close!.lost))), X = (v: number) => 50 + (v / most) * 48;
  const cars = useMemo<Runner[]>(() => { const p = [...people.values()].find((x) => x.team === team), o = [...people.values()].find((x) => x.team !== team); return p && o ? [{ code: "AHEAD", team: teamOf(year, o.team), second: false, ghost: true, from: -0.3, at: 0.03 + 0.6 / 80 }, { code: p.code, team: teamOf(year, p.team), second: p.second, ghost: false, from: -0.42, at: 0.02 }] : []; }, [team, people, year]);
  const pieces = useMemo(() => data.sections.map((s) => ({ from: s.start, to: s.end, color: COLOR[s.kind], wide: 8 })), [data]), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: team, ms: 1200 });
  return (
    <Feature id="following" race={race.id} title={TITLE} say={`${followingSay(data, team, isSlowed(race.id))}${rows.length ? ` ${TEAMS_ALIKE}` : ""}`}
      facts={[{ value: me?.close ? `${signed(me.close.lost)} s` : "–", label: me?.close ? `A lap less than 1 s behind, from ${me.close.laps} laps` : `${team}: too few laps` }, { value: me?.near ? `${signed(me.near.lost)} s` : "–", label: me?.near ? `A lap 1 to 2 s behind, from ${me.near.laps} laps` : "1 to 2 s behind: too few laps" },
        { value: me?.close ? `${signed(me.close.held)} s` : "–", label: "What the slower car ahead alone would cost" }, { value: `${signed(data.earlier.close)} s`, label: "The average of earlier seasons, less than 1 s behind" }]}
      notes={<details>
        <summary>How it is worked out, and what it cannot tell apart</summary>
        <div>
          <p>True race pace takes tyres, tyre age, fuel and the track out of every clean lap. What is left on laps that began close behind another car is compared with the same car's laps on a clear road, more than 2 seconds behind. Both need at least {data.least.such} laps in the race.</p>
          <p>A car can lose time behind another one for two reasons: the car ahead is slower and in the way, or the air behind it takes grip away. Lap times cannot tell the two apart. So the page also shows what the pace of the car ahead alone would cost.</p>
          <p>Speeds are compared with the same driver's laps on a clear road on the same kind of tyre within {data.around} laps.</p>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage">
          <canvas ref={canvas} className="plan" role="img" aria-label="The circuit with its kinds of corner in different colours, and one car close behind another" />
          {shown ? <><div className="speeds">{data.kinds.map((k, i) => <div key={k} style={{ borderColor: COLOR[k] }}><b>{signed(shown.change[i], 1)}</b><span>km/h {k === "straights" ? "on straights" : `in ${k}`}</span></div>)}</div>
            <p className="cap">Average speed less than a second behind another car, against a clear road: {speeds ? team : "all teams together"}, {shown.laps} laps.{speeds ? "" : ` ${team} has too few.`}</p></> : <p className="cap">Too few laps to compare speeds in this race.</p>}
        </div>
        <div className="bars">
          <p className="cap">Seconds a lap lost less than a second behind another car. The thin line is what the pace of the car ahead alone would cost.</p>
          {rows.length ? <ol style={{ height: rows.length * 42 }}>
            {rows.map(([name, t], i) => <li key={name} style={{ transform: `translateY(${i * 100}%)` }}><button aria-pressed={name === team} onClick={() => pick(name)} aria-label={`${name}: ${secs(t.close!.lost)} a lap ${t.close!.lost < 0 ? "gained" : "lost"}`}>
              <Plate year={year} team={name} /><span className="axis"><i style={{ left: `${Math.min(50, X(t.close!.lost))}%`, width: `${Math.abs(X(t.close!.lost) - 50)}%`, background: name === team ? "#fff" : "#ff3b2e" }} /><em style={{ left: "50%", width: `${Math.max(0, Math.min(50, X(t.close!.held) - 50))}%` }} /></span><b>{signed(t.close!.lost)}</b><small>{t.close!.laps} laps</small>
            </button></li>)}
          </ol> : <p className="none">Nothing to compare in this race.</p>}
          <p className="cap">Longer bars do not mean a worse car: over other races, a team's earlier figure did not predict its next one any better than the average of all teams.</p>
        </div>
      </div>
    </Feature>
  );
}
