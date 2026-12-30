import { useMemo, useState } from "react";
import type { CornerTrace, Prints } from "../lib/data";
import { guesses, printSay, right } from "../lib/drivers";
import { personOf } from "../lib/grid";
import { Helmet, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { Pick, useDriver } from "../ui/Pick";
import { useTrack } from "../ui/useTrack";

const TITLE = "Can one corner give a driver away?";
export default function Fingerprint({ race, query }: { race: string | null; query: URLSearchParams }) {
  const shown = useShown(race), data = useData<Prints>(shown && `races/${shown.race.id}-fingerprint.json`);
  return shown && data ? <Page key={shown.race.id} {...shown} data={data} query={query} /> : <Loading race={race} title={TITLE} />;
}
const shade = (v: number) => (v >= 0.8 ? "#ff3b2e" : v >= 0.5 ? "#c91008" : v > 0 ? "#7d0a05" : "#4b4a52");
const W = 1000, H = 150;
const line = (v: number[], lo: number, hi: number) => v.map((y, i) => `${i ? "L" : "M"}${((i / (v.length - 1)) * W).toFixed(1)} ${(H - 6 - ((y - lo) / (hi - lo)) * (H - 12)).toFixed(1)}`).join("");

/** Speed and throttle through one corner, for the driver and the teammate. */
function Shape({ one, two, name, before, step, last, mate }: { one: CornerTrace; two?: CornerTrace; name: string; before: number; step: number; last: string; mate: string | null }) {
  const all = [...one.speed, ...(two?.speed ?? [])], lo = Math.min(...all) - 5, hi = Math.max(...all) + 5, at = (before / (one.speed.length - 1)) * W;
  const rows = [["Speed", "speed", lo, hi], ["Throttle", "throttle", -3, 103]] as const;
  return (
    <figure className="corner trace-in">
      {rows.map(([word, key, a, b]) => (
        <div className="shape" key={key}><span>{word}</span>
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img" aria-label={`${word} through turn ${name}`}>
            <line x1={at} x2={at} y1={0} y2={H} stroke="#5c5b63" vectorEffect="non-scaling-stroke" />
            {two && <path d={line(two[key], a, b)} fill="none" stroke="#a3a1a6" strokeWidth="2" vectorEffect="non-scaling-stroke" />}
            <path d={line(one[key], a, b)} fill="none" stroke="#ff3b2e" strokeWidth="3" vectorEffect="non-scaling-stroke" />
          </svg>
        </div>
      ))}
      <figcaption className="turn-at"><span>{before * step} m before</span><span style={{ left: `${(at / W) * 100}%` }}>Turn {name}</span><span>{(one.speed.length - before) * step} m after</span></figcaption>
      <p className="cap key"><i style={{ background: "#ff3b2e" }} />{last}, lap {one.lap}{two && mate && <><i style={{ background: "#a3a1a6" }} />{mate}, lap {two.lap}</>}</p>
    </figure>
  );
}

function Page({ race, circuit, people, data, query }: Shown & { data: Prints; query: URLSearchParams }) {
  const { year } = race, last = (c: string) => personOf(year, c).last, codes = [...people.keys()].filter((c) => data.traces[c]);
  const [code, pick] = useDriver(codes, query.get("d")), answers = data.answers[code];
  const mate = codes.find((c) => c !== code && people.get(c)!.team === people.get(code)!.team) ?? null;
  const share = useMemo(() => data.corners.map((_, k) => { const q = (answers ?? []).filter((a) => a[1] === k); return q.length ? q.filter((a) => right(a, code)).length / q.length : null; }), [data, answers, code]);
  const best = share.reduce<number>((b, v, i) => ((v ?? -1) > (share[b] ?? -1) ? i : b), 0);
  const [chosen, look] = useState<number | null>(null), corner = chosen ?? best, here = (answers ?? []).filter((a) => a[1] === corner), top = here.length ? guesses(here).slice(0, 5) : [];
  const pieces = useMemo(() => data.corners.map((c, i) => ({ from: c.at - 0.012 < 0 ? 0 : c.at - 0.012, to: Math.min(1, c.at + 0.012), color: i === corner ? "#fff" : shade(share[i] ?? 0), wide: i === corner ? 14 : 11 })), [data, share, corner]);
  const strong = useMemo(() => new Set([data.corners[corner].name]), [data, corner]);
  const { canvas } = useTrack(circuit, pieces, strong, undefined, undefined, { key: code }), one = data.traces[code]?.[corner], total = (answers ?? []).filter((a) => right(a, code)).length;
  const mateWins = mate && here.length ? here.filter((a) => a[2] === mate).length : 0;
  return (
    <Feature id="fingerprint" race={race.id} title={TITLE} say={printSay(data, code, corner, mate, last)}
      facts={data.silent ? [{ value: "0", label: "Drivers named: it failed on this season" }, { value: data.corners.length, label: "Corners of this circuit that can be compared" }, { value: codes.length, label: "Drivers with a clean lap to show" }] : [{ value: answers ? `${Math.round((total / answers.length) * 100)}%` : "–", label: `${last(code)} named right in this race` }, { value: `${Math.round(100 / data.drivers.length)}%`, label: `By guessing among ${data.drivers.length} drivers` },
        { value: answers ? answers.length : 0, label: "Corners read, from up to six laps" }]}
      notes={<details>
        <summary>What it has learned, and what it has not</summary>
        <div>
          <p><b>It knows a driver in a familiar car, not a driving style.</b> When both teammates of the season before stayed, it told them apart in about three of four corners. When a driver had joined a new team, it mostly picked the teammate who was already there. It is never used here to say who is better.</p>
          <p>The two cars of a team are not exactly the same, and small differences between them may help it. It reads speed, throttle, brake, gear and engine speed from 320 metres before a corner to 192 metres after it, and no names, numbers or teams.</p>
          {data.silent ? <p>For 2026 it had learned from 2024 and 2025. The season was used once to test it, and it failed. So its answers for these races are not shown, and it will not be changed and tried on 2026 again.</p>
            : <p>For this race it learned from {data.learned.join(" and ")} only. All answers were worked out beforehand on a laptop, and none was chosen or improved after seeing these races.{data.new.length > 0 && ` No answer: ${data.new.map(last).join(", ")}, who drove too few races in those seasons.`}</p>}
        </div>
      </details>}>
      <div className="chase">
        <Pick people={people} year={year} code={code} codes={codes} pick={(c) => { pick(c); look(null); }}>
          <label className="versus"><span>Turn</span><select value={corner} onChange={(e) => look(Number(e.target.value))}>{data.corners.map((c, i) => <option key={i} value={i}>{c.name}{share[i] === null ? "" : `, ${Math.round(share[i]! * 100)}% right`}</option>)}</select></label>
        </Pick>
        <div className="diagnose">
          <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={`The circuit. White: turn ${data.corners[corner].name}.${data.silent ? "" : ` The redder a corner, the more often the network names ${last(code)} there`}`} />
            <p className="cap">{data.silent ? "White: the turn shown." : "More red: named right more often there. White: the turn shown."}</p></div>
          <div className="causes" aria-live="polite">
            {data.silent ? <><h3 className="sub">It names nobody</h3><p className="none">On this season it was no better than guessing. Choose a turn to see how {last(code)} drove through it{mate ? `, next to ${last(mate)} in the same car` : ""}.</p></> : <>
            <h3 className="sub">{answers ? `Turn ${data.corners[corner].name}: who does it name?` : "Not learned"}</h3>
            {top.length ? <ol className="named">{top.map(([c, v]) => <li key={c} className={c === code ? "top" : undefined}><span className="nm">{people.get(c) ? <Helmet who={people.get(c)!} /> : null}{c}</span><i><em style={{ width: `${v * 100}%` }} /></i><b>{Math.round(v * 100)}%</b></li>)}</ol>
              : <p className="none">{answers ? "No lap without missing readings here." : "The network has not learned this driver."}</p>}
            {top.length > 0 && <p className="cap">Average over {here.length} {here.length === 1 ? "lap" : "laps"}. The real driver is in red.{mateWins > 0 ? ` It named the teammate ${mateWins === 1 ? "once" : `${mateWins} times`}.` : ""}</p>}
            </>}
          </div>
        </div>
        {one && <div className="pad"><Shape key={`${code}${corner}`} one={one} two={mate ? data.traces[mate]?.[corner] : undefined} name={data.corners[corner].name} before={data.before} step={data.step} last={last(code)} mate={mate && last(mate)} /></div>}
      </div>
    </Feature>
  );
}
