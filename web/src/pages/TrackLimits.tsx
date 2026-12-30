import { useEffect, useMemo, useState } from "react";
import type { Limits } from "../lib/data";
import { count, limitsSay } from "../lib/cases";
import { lapTime } from "../lib/format";
import { lastOf } from "../lib/grid";
import { Helmet, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "Where do drivers leave the track?";
export default function TrackLimits({ race }: { race: string | null }) {
  const shown = useShown(race), data = useData<Limits>(shown && `races/${shown.race.id}-limits.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} /> : <Loading race={race} title={TITLE} />;
}
/** More deleted laps, more red. */
const shade = (v: number) => (v > 0.66 ? "#ff3b2e" : v > 0.33 ? "#d11008" : "#8f0a05");

function Page({ race, circuit, people, data }: Shown & { data: Limits }) {
  const sessions = [...new Set(data.laps.map((l) => l.session))], [session, choose] = useState<string | null>(null), [turn, look] = useState<string | null>(null);
  const last = (c: string) => lastOf(race.year, c), by = useMemo(() => count(data, session), [data, session]), most = Math.max(1, ...by.values());
  const rows = [...by].sort((a, b) => b[1] - a[1]), n = rows.reduce((s, [, v]) => s + v, 0), picked = turn && by.has(turn) ? turn : (rows[0]?.[0] ?? null);
  const pieces = useMemo(() => circuit.corners.filter((c) => by.get(c.name)).map((c) => ({ from: Math.max(0, c.at - 0.022), to: Math.min(1, c.at + 0.022), color: c.name === picked ? "#fff" : shade(by.get(c.name)! / most), wide: 9 + 7 * (by.get(c.name)! / most) })), [circuit, by, most, picked]);
  const strong = useMemo(() => new Set(circuit.corners.filter((c) => by.get(c.name)).map((c) => c.name)), [circuit, by]);
  const [running, run] = useState(false);
  useEffect(() => {
    if (!running) return;
    const i = session ? sessions.indexOf(session) : -1, t = setTimeout(() => { if (i + 1 < sessions.length) choose(sessions[i + 1]); else { choose(null); run(false); } }, 1100);
    return () => clearTimeout(t);
  }, [running, session]); // eslint-disable-line react-hooks/exhaustive-deps
  const { canvas } = useTrack(circuit, pieces, strong, undefined, undefined, { key: `${session}`, way: "swell", ms: 600 }), mine = data.laps.filter((l) => (l.turn ?? "?") === picked && (!session || l.session === session));
  const years = Object.entries(data.years).map(([y, t]) => ({ y, n: Object.values(t).reduce((a, b) => a + b, 0), top: Object.entries(t).sort((a, b) => b[1] - a[1])[0] }));
  const practice = data.laps.filter((l) => l.session.startsWith("Practice")).length, drivers = new Set(data.laps.map((l) => l.code)).size, name = (t: string) => (t === "?" ? "Not named" : `Turn ${t}`);
  return (
    <Feature id="limits" race={race.id} title={TITLE} say={limitsSay(data, session, last)}
      facts={[{ value: data.laps.length, label: "Lap times deleted over the weekend" }, { value: picked ? name(picked) : "–", label: `${by.get(picked ?? "") ?? 0} deleted here${session ? `, ${session.toLowerCase()}` : ""}` }, { value: drivers, label: "Drivers who lost at least one lap time" }]}
      notes={<details>
        <summary>This circuit in other seasons</summary>
        <div>
          <table>
            <thead><tr><th scope="col">Season</th><th scope="col">Deleted lap times</th><th scope="col">Most at</th></tr></thead>
            <tbody>{years.map((q) => <tr key={q.y}><th scope="row">{q.y}</th><td>{q.n}</td><td>{q.top[0] === "not named" ? "not named" : `turn ${q.top[0]}`}, {q.top[1]}</td></tr>)}</tbody>
          </table>
          <p>These numbers cannot be compared from year to year. The rules, the way they are enforced, the kerbs and the gravel changed in between{data.since > 2020 ? `, and before ${data.since} this circuit had other turns` : ""}.{practice > 0 && ` Of those of ${race.year}, ${practice} were in practice. Race control does not name the laps of practice in every season.`}</p>
          <p>A deleted lap time in a race is a strike on the way to a penalty. In qualifying the lap itself is lost.</p>
        </div>
      </details>}>
      <div className="split cars">
        <div className="stage"><canvas ref={canvas} className="plan tall" role="img" aria-label={`The ${race.event} circuit. ${rows.map(([t, v]) => `${name(t)}: ${v}`).join(", ") || "No deleted laps"}`} /></div>
        <div className="bars">
          <div className="zoom" role="group" aria-label="Session">
            <button aria-pressed={!session} onClick={() => { run(false); choose(null); }}>Whole weekend</button>
            {sessions.map((s) => <button key={s} aria-pressed={s === session} onClick={() => { run(false); choose(s); }}>{s}</button>)}
          </div>
          {sessions.length > 1 && <button className="b dark play-all" onClick={() => { if (running) return run(false); choose(sessions[0]); run(true); }}>{running ? "Stop" : "Play the weekend"}</button>}
          <p className="cap">Deleted lap times by turn. Choose a turn to see whose they were.</p>
          <ol className="turns">
            {rows.map(([t, v]) => (
              <li key={t}><button aria-pressed={t === picked} onClick={() => look(t)}><b>{name(t)}</b><span className="axis"><i style={{ left: 0, width: `${(v / most) * 100}%`, background: t === picked ? "#fff" : shade(v / most) }} /></span><b>{v}</b></button></li>
            ))}
          </ol>
          {picked && <p className="cap">{name(picked)}{n ? `, ${Math.round((by.get(picked)! / n) * 100)}% of them` : ""}:</p>}
          <ul className="deleted">
            {[...new Set(mine.map((l) => l.code))].map((c) => { const q = mine.filter((l) => l.code === c); return (
              <li key={c} title={q.map((l) => `${l.session} ${lapTime(l.time)}`).join(", ")}>{people.get(c) && <Helmet who={people.get(c)!} />}<b>{people.get(c) ? c : last(c)}</b><small>{q.length > 1 ? `${q.length} laps` : q[0].time ? lapTime(q[0].time) : "1 lap"}</small></li>
            ); })}
          </ul>
        </div>
      </div>
    </Feature>
  );
}
