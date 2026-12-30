import { raceOf } from "../lib/races";
import { useEffect, useMemo, useState } from "react";
import type { Circuit, Roster } from "../lib/data";
import { teamOf } from "../lib/grid";
import { extraPoint, rulesOf, seasonSay, TABLE_NAME } from "../lib/round";
import { useSettings } from "../lib/settings";
import { hadFastest, hadSprints, isReal, realRules, standings, TABLES, withTable, type Row, type Rules, type SeasonFile, type Table } from "../lib/standings";
import type { Runner } from "../lib/trackview";
import grid from "../lib/grid.json";
import { everyone, Helmet, Plate, useData } from "../ui/bits";
import { useWide } from "../ui/Longer";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "Would someone else be champion?", YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026], ROW = 38, ORDER: Table[] = ["real", 2003, 1991, "wins"];
export default function SeasonWhatIf({ race }: { race: string | null }) {
  const shown = useShown(race), [asked, choose] = useState<number | null>(null), year = asked ?? shown?.race.year, arrived = useData<SeasonFile>(year ? `seasons/${year}.json` : null), [data, keep] = useState<SeasonFile | null>(null);
  useEffect(() => { if (arrived) keep(arrived); }, [arrived]);  // the season on screen stays until the next one is there
  return shown && data ? <Page key={`${shown.race.id}${data.year}`} {...shown} data={data} choose={choose} /> : <Loading race={race} title={TITLE} />;
}
const drawn = (year: number): boolean => String(year) in grid && year >= 2024;

function Page({ race, circuit, data, choose }: Shown & { data: SeasonFile; choose: (y: number) => void }) {
  const homes = useData<Roster[]>("rosters.json"), { year } = data, end = data.races.length, { motion } = useSettings(), [rules, set] = useState<Rules>(realRules(year)), [of, show] = useState<"drivers" | "teams">("drivers"), [after, go] = useState(end), [playing, play] = useState(false);
  useEffect(() => { if (!playing) return; if (after >= end) { play(false); return; } const k = setTimeout(() => go(after + 1), motion ? 750 : 1200); return () => clearTimeout(k); }, [playing, after, end, motion]);
  const now = useMemo(() => standings(data, rules, of, after), [data, rules, of, after]), real = useMemo(() => standings(data, realRules(year), of, after), [data, year, of, after]), changed = !isReal(rules, year), it = data.races[after - 1];
  // Everyone of the season keeps one row, in the same order in the page, so that the rows can move.
  const all = useMemo(() => standings(data, realRules(year), of).map((r) => r.id).sort(), [data, year, of]), people = useMemo(() => {
    const teams: Record<string, string> = {};
    for (const r of data.races) for (const [d, t] of r.cars) teams[data.drivers[d].code] = data.teams[t];
    return drawn(year) ? everyone(year, teams, homes ?? []) : null;
  }, [data, year, homes]);
  const name = (r: { id: string }) => (of === "drivers" ? data.drivers[r.id].name : data.teams[r.id]), wins = rules.table === "wins", mark = (r: Row) => (wins ? `${r.places[0]}` : `${r.points}`), top = Math.max(1, ...now.map((r) => (wins ? r.places[0] : r.points)));
  const there = useData<Circuit>(it.circuit && it.circuit !== race.id ? `circuits/${it.circuit}.json` : null), map = it.circuit === race.id ? circuit : there, extra = rules.fastest ? extraPoint(data, after - 1) : null, first = [...it.cars].filter((c) => typeof c[2] === "number").sort((a, b) => Number(a[2]) - Number(b[2])).slice(0, 3);
  const whole = useWide(), moved = now.filter((r) => real.find((x) => x.id === r.id)?.place !== r.place).length;
  // On a phone the table comes first, and the rules that change it follow.
  const choices = (
          <div className="rules stays">
            <h2 className="sub">The rules</h2>
            <div className="tables" role="group" aria-label="Points table">{ORDER.map((t) => <button key={t} aria-pressed={rules.table === t} onClick={() => set(withTable(rules, t, year))}><b>{TABLE_NAME[t]}</b><small>{t === "wins" ? "No points at all" : TABLES[t].join(" ")}</small></button>)}</div>
            {(hadSprints(year) || hadFastest(year)) && <div className="switches">
              {hadSprints(year) && <label><input type="checkbox" checked={rules.sprints} onChange={(e) => set({ ...rules, sprints: e.target.checked })} />Count sprints</label>}
              {hadFastest(year) && <label><input type="checkbox" checked={rules.fastest} onChange={(e) => set({ ...rules, fastest: e.target.checked })} />Point for the fastest lap</label>}
            </div>}
            {changed && <button className="b dark" onClick={() => set(realRules(year))}>Back to the real rules</button>}
            <h2 className="sub after-race">After {it.name}</h2>
            <p className="cap" aria-live="polite">Race {after} of {end}. {first.map((c) => data.drivers[c[0]].name).join(", ").replace(/, ([^,]*)$/, " and $1")} finished first, second and third.{extra ? ` ${extra} got the point for the fastest lap.` : ""}{it.sprint.length ? ` This weekend had a sprint${rules.sprints ? "" : ", which is not counted"}.` : ""}</p>
            {map ? <Where key={it.event} map={map} cars={people ? first.slice(0, 1).flatMap(([d, t]) => { const who = people.get(data.drivers[d].code); return who ? [{ code: who.code, team: teamOf(year, data.teams[t]), second: who.second, ghost: false, at: 0.01 }] : []; }) : []} name={it.name} /> : <p className="cap quiet">We have no outline of this circuit as it was in {year}.</p>}
          </div>
  ), table = (
          <div className="pad-top">
            <div className="tools"><button className="b" onClick={() => { if (playing) { play(false); return; } if (after >= end) go(1); play(true); }}>{playing ? "Pause" : "Play the season"}</button>{year === race.year && <button className="b dark" onClick={() => { play(false); go(data.races.findIndex((r) => r.circuit === race.id) + 1); }}>After {raceOf(race.id)?.place}</button>}</div>
            <label className="gapline lap-slider"><input type="range" min={1} max={end} value={after} onChange={(e) => { play(false); go(Number(e.target.value)); }} aria-label="Race of the season" aria-valuetext={`After ${it.name}`} /></label>
            <ol className="lucky table" style={{ height: now.length * ROW }}>{all.filter((id) => now.some((r) => r.id === id)).map((id) => { const i = now.findIndex((r) => r.id === id), r = now[i], was = real.find((x) => x.id === id)?.place ?? r.place, by = was - r.place, who = of === "drivers" ? people?.get(data.drivers[id].code) : undefined; return (
              <li key={id} style={{ transform: `translateY(${i * ROW}px)` }}><span className="n">{r.place}</span>{who ? <Helmet who={who} /> : of === "teams" && drawn(year) ? <Plate year={year} team={data.teams[id]} /> : <span />}<b className="nm">{name(r)}</b>
                <span className="axis"><i style={{ left: 0, width: `${(Math.max(0, wins ? r.places[0] : r.points) / top) * 100}%` }} /></span><b className="pts">{mark(r)}</b><b className={by > 0 ? "won" : by < 0 ? "lost" : "lost level"}>{!changed ? "" : by > 0 ? `+${by}` : by < 0 ? `−${-by}` : "0"}</b></li>
            ); })}</ol>
            <p className="cap">{wins ? "Wins" : "Points"} after {it.name}.{changed ? " The last number is the change of place against the real rules." : ""}</p>
          </div>
  );
  return (
    <Feature id="season" race={race.id} title={TITLE} say={seasonSay(data, rules)} warn={changed ? "Teams and drivers would have raced differently under other rules. This only counts the same results in another way." : undefined}
      facts={[{ value: name(now[0]), label: after === end ? `First after all ${end} races` : `First after ${it.name}` }, { value: wins ? now[0].places[0] - now[1].places[0] : now[0].points - now[1].points, label: `${wins ? "Wins" : "Points"} ahead of ${name(now[1])}` }, { value: moved, label: `${of === "drivers" ? "Drivers" : "Teams"} in another place than with the real rules` },
        { value: data.races.filter((r) => r.sprint.length).length, label: `Sprints in ${year}${rules.sprints || !hadSprints(year) ? "" : ", not counted here"}` }]}
      notes={<details>
        <summary>Every rule that was used for {year}</summary>
        <div>
          <ul className="dots">{rulesOf(data).map((r) => <li key={r}>{r}</li>)}</ul>
          <p>With another points table, a race under 75% of its distance gives half points, as was the rule in most years. The older tables knew no sprints and no point for the fastest lap, so both are left out at first. If you switch them on, they give the points of the season you see. Neither can be added to a year that did not have it.</p>
          <p>"Most wins first" orders everyone by wins, then second places, and so on. Points only decide when all of these are equal.</p>
          <p>Places and fastest laps: F1DB, under the licence CC BY 4.0. Its points were not used. The official totals that the check compares with are from the FIA's own documents.</p>
        </div>
      </details>}>
      <div className="chase">
        <div className="who"><div className="zoom left" role="group" aria-label="Season">{YEARS.map((y) => <button key={y} aria-pressed={y === year} onClick={() => choose(y)}>{y}</button>)}</div><div className="zoom" role="group" aria-label="Standings"><button aria-pressed={of === "drivers"} onClick={() => show("drivers")}>Drivers</button><button aria-pressed={of === "teams"} onClick={() => show("teams")}>Teams</button></div></div>
        <div className="diagnose">
          {whole ? <>{choices}{table}</> : <>{table}{choices}</>}
        </div>
      </div>
    </Feature>
  );
}
function Where({ map, cars, name }: { map: Circuit; cars: Runner[]; name: string }) {
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), key = cars.map((c) => c.code).join(), same = useMemo(() => cars, [key]), { canvas } = useTrack(map, nothing, none, [48, 30], same); // eslint-disable-line react-hooks/exhaustive-deps
  return <canvas ref={canvas} className="plan" role="img" aria-label={`The circuit of ${name}${cars[0] ? `, with the winner, ${cars[0].code}` : ""}`} />;
}
