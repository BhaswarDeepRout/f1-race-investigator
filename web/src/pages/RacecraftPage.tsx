import { useEffect, useMemo, useState } from "react";
import { DEFENDED, racecraftSay } from "../lib/chain";
import type { Racecraft } from "../lib/data";
import { personOf, teamOf } from "../lib/grid";
import { replayLink } from "../lib/route";
import { ordinal, secs } from "../lib/say";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { Helmet, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "Who won places on the track?";
export default function RacecraftPage({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Racecraft>(shown && `races/${shown.race.id}-racecraft.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, circuit, people, data, query }: Shown & { data: Racecraft; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = [...people.keys()].filter((c) => data.drivers[c]), { motion } = useSettings();
  const [code, pick] = useDriver(codes, query.get("d")), mine = data.passes.filter((p) => p.by === code || p.on === code), [k, look] = useState(0), p = mine[Math.min(k, mine.length - 1)];
  const [step, move] = useState(1); // 0: before the pass, 1: after it
  useEffect(() => { if (!p || !motion) return; move(0); const t = setTimeout(() => move(1), 900); return () => clearTimeout(t); }, [p, motion]);
  const t = data.drivers[code], s = data.starts[code], shown = motion ? step : 1;
  const cars = useMemo<Runner[]>(() => {
    if (!p || p.at === null) return [];
    return [[p.by, shown ? 0.014 : -0.014], [p.on, shown ? -0.014 : 0.014]].flatMap(([c, off]) => { const who = people.get(c as string); return who ? [{ code: who.code, team: teamOf(year, who.team), second: who.second, ghost: false, from: p.at! - (off as number), at: p.at! + (off as number) }] : []; });
  }, [p, shown, people, year]);
  const pieces = useMemo(() => mine.flatMap((q) => (q.at === null ? [] : [{ from: Math.max(0, q.at - 0.008), to: Math.min(1, q.at + 0.008), color: q === p ? "#fff" : q.by === code ? "#ff3b2e" : "#6a6972", wide: q === p ? 15 : 11 }])), [mine.length, code, p]); // eslint-disable-line react-hooks/exhaustive-deps
  const none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(circuit, pieces, none, [58, 34], cars, { key: `${p?.lap}${p?.by}${p?.on}${shown}`, ms: 700 }), out = Object.entries(data.not_counted);
  return (
    <Feature id="racecraft" race={race.id} title={TITLE} say={racecraftSay(data, code, last)}
      facts={[{ value: s ? `${s.won > 0 ? "+" : s.won < 0 ? "−" : ""}${Math.abs(s.won)}` : "–", label: "Places won at the start" }, { value: `${t.made} / ${t.lost}`, label: "Overtakes made and lost" },
        { value: t.defending.laps >= DEFENDED ? `${Math.round((t.defending.held / t.defending.laps) * 100)}%` : "–", label: t.defending.laps >= DEFENDED ? `Of ${t.defending.laps} laps under attack ended still ahead` : `Only ${t.defending.laps} laps under attack` }, { value: data.passes.length, label: "Overtakes in the whole race" }]}
      notes={<details>
        <summary>What counts as an overtake, and every driver as a table</summary>
        <div>
          <p>An overtake: a car that began a lap behind another one on the same lap crosses the line in front of it, on a lap with a clear track, and neither of them made a pit stop. A pass of a car that was failing counts too: leaving those out was no better, judged by the speed that each car measured itself. Two cars that swap places twice on one lap count as none.</p>
          <p>Not counted here: {out.length ? out.map(([w, v]) => `${v} ${v === 1 ? "change" : "changes"} of order (${w})`).join(", ") : "nothing"}. A teammate who lost at least a second on the lap may have been asked to move over. A pass in the first corners after a safety car is missed when a yellow flag was shown later on that lap.</p>
          <p>The grid place is the FIA's own number, also when a place in front stayed empty. Places won at the start are counted only among the cars that got through lap 1.</p>
          <table>
            <thead><tr><th scope="col">Driver</th><th scope="col">Grid</th><th scope="col">After lap 1</th><th scope="col">Made</th><th scope="col">Lost</th><th scope="col">Laps under attack</th><th scope="col">Still ahead</th></tr></thead>
            <tbody>{codes.map((c) => { const d = data.drivers[c], g = data.starts[c]; return <tr key={c}><th scope="row">{last(c)}</th><td>{g ? ordinal(g.grid) : "–"}</td><td>{g ? ordinal(g.after) : "–"}</td><td>{d.made}</td><td>{d.lost}</td><td>{d.defending.laps}</td><td>{d.defending.held}</td></tr>; })}</tbody>
          </table>
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={(c) => { pick(c); look(0); }} />
        <div className="diagnose">
          <div className="field">
            <canvas ref={canvas} className="plan" role="img" aria-label={p ? `The circuit. ${last(p.by)} passes ${last(p.on)} on lap ${p.lap}` : "The circuit"} />
            <p className="cap">{p ? p.at === null ? "Too much telemetry is missing to show where this pass happened." : `Lap ${p.lap}: ${last(p.by)} gets past ${last(p.on)}. Red marks are places won, grey ones places lost.` : `${last(code)} was in no overtake on a clear track.`}</p>
          </div>
          <div className="moves-list">
            <h3 className="sub">{mine.length ? "Overtakes in order" : "No overtakes"}</h3>
            <ol>
              {mine.map((q, i) => { const made = q.by === code, o = made ? q.on : q.by; return (
                <li key={`${q.lap}${o}${made}`}><button aria-pressed={q === p} onClick={() => look(i)}>
                  <span className="n">{q.lap}</span>{people.get(o) ? <Helmet who={people.get(o)!} /> : <span />}<span><b>{made ? `Passed ${last(o)}` : `Passed by ${last(o)}`}</b><small>{secs(q.gap, 1)} behind before it, {secs(q.after, 1)} ahead after</small></span><b className={made ? "won" : "lost"}>{made ? "+1" : "−1"}</b>
                </button></li>
              ); })}
            </ol>
            {p && <div className="cta"><a className="b dark" href={replayLink(race.id, { lap: p.lap, d: code })}>Watch the lap</a></div>}
          </div>
        </div>
      </div>
    </Feature>
  );
}
