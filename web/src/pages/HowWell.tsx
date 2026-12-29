import { useEffect, useState } from "react";
import { afterTheTest, ALL, count, ENTRIES, GROUPS, nameOf, word, type Id, type Result } from "../lib/groups";
import { featureLink, type Group } from "../lib/route";
import { raceOf, raceOfDay } from "../lib/races";
import { recall, useSettings } from "../lib/settings";
import { Mark } from "../ui/Mark";

const RESULTS: [Result, string, string][] = [["passed", "Passed", "passed"], ["failed", "Failed", "failed"], ["few", "Too few cases", "had too few cases to tell"], ["artificial", "Artificial only", "could be tried on artificial faults only"]];
const big = (s: string) => s[0].toUpperCase() + s.slice(1);

export default function HowWell({ query }: { query: URLSearchParams }) {
  const [group, inGroup] = useState<Group | null>(() => GROUPS.find((g) => g === query.get("group")) ?? null), [result, only] = useState<Result | null>(() => RESULTS.find(([r]) => r === query.get("state"))?.[0] ?? null);
  const race = raceOf(recall("race"))?.id ?? raceOfDay(), shown = ALL.filter((id) => (!group || ENTRIES[id].group === nameOf(group)) && (!result || ENTRIES[id].result === result)), t = afterTheTest();
  useEffect(() => { document.title = "How well does it work? | Race Investigator"; }, []);
  // The address keeps the choice, so that a link shows the same rows. The way back does not fill up.
  useEffect(() => {
    const q = new URLSearchParams([...(group ? [["group", group]] : []), ...(result ? [["state", result]] : [])]).toString();
    history.replaceState(history.state, "", `#/how-well${q ? `?${q}` : ""}`);
  }, [group, result]);
  return (
    <>
      <header className="banner works">
        <div className="in">
          <div>
            <h1>How well does it work?</h1>
            <p>{big(word(ALL.length))} features, each held against something known. {count("passed")} passed, {count("failed")} failed, {count("few")} had too few cases to tell, and {count("artificial")} could be tried on artificial faults only.</p>
          </div>
          <Marks shown={shown} />
          <div className="sums" role="group" aria-label="Show one result">
            {RESULTS.map(([r, name]) => <button key={r} aria-pressed={result === r} onClick={() => only(result === r ? null : r)}><b>{count(r)}</b><span><Mark of={r} />{name}</span></button>)}
          </div>
        </div>
      </header>
      <section className="in block checks-table">
        <div className="explain">
          <p>A check compares a feature with facts that it did not see. It passes only if it also beats a simpler way of doing the same.</p>
          <p>The season 2026 was kept back and used once, after everything was frozen. Of the {word(t.had)} features that had passed before and were in that test, {word(t.held)} held, {word(t.failed)} failed and {word(t.few)} had too few cases. The other {word(t.others)} with "passed" were not in it.</p>
        </div>
        <div className="tools">
          <div className="zoom" role="group" aria-label="Show one group">
            {[null, ...GROUPS].map((g) => <button key={g ?? "all"} aria-pressed={group === g} onClick={() => inGroup(g)}>{g ? nameOf(g) : "All groups"}</button>)}
          </div>
          <p role="status">{shown.length} of {ALL.length} shown{result && <> <button className="clear" onClick={() => only(null)}>Show every result</button></>}</p>
        </div>
        <table role="table">
          <caption className="hide">All features with the result of their check, the numbers behind it, and the main limit</caption>
          <thead role="rowgroup"><tr role="row">{["Feature", "Result", "On 2024 and 2025", "On 2026, used once", "Main limit"].map((h) => <th key={h} role="columnheader" scope="col">{h}</th>)}</tr></thead>
          <tbody role="rowgroup">{shown.map((id) => <Row key={id} id={id} race={race} />)}</tbody>
        </table>
        {!shown.length && <p className="none">No feature of {group && nameOf(group)} has this result. <button className="b dark" onClick={() => only(null)}>Show every result</button></p>}
      </section>
    </>
  );
}

function Row({ id, race }: { id: Id; race: string }) {
  const f = ENTRIES[id], name = RESULTS.find(([r]) => r === f.result)![1], said = f.state.toLowerCase() !== name.toLowerCase() && f.state;
  return (
    <tr role="row" className={f.result}>
      <th role="rowheader" scope="row"><a href={featureLink(id, race)}>{f.name}</a><small>{f.group}</small></th>
      <td role="cell" className="res"><b><Mark of={f.result} />{name}</b>{said && <small>{big(said)}</small>}</td>
      <td role="cell" data-on="On 2024 and 2025">{f.brief}</td>
      <td role="cell" data-on="On 2026, used once">{f.tests ? <>{!f.tests.locked.startsWith("no verdict") && <b className="then">{big(f.tests.locked)}. </b>}{f.tests.line}</> : <span className="quiet">Not in the test.</span>}</td>
      <td role="cell" data-on="Main limit">{f.limit}</td>
    </tr>
  );
}

/** One mark for each feature. They stand in the order of the list, then move to their result. */
function Marks({ shown }: { shown: Id[] }) {
  const { motion } = useSettings(), [sorted, sort] = useState(!motion);
  useEffect(() => { const t = setTimeout(() => sort(true), 350); return () => clearTimeout(t); }, []);
  const order = RESULTS.flatMap(([r]) => ALL.filter((id) => ENTRIES[id].result === r)), gap = 2, width = ALL.length + gap * (RESULTS.length - 1);
  const place = (id: Id) => { const i = order.indexOf(id); return i + gap * RESULTS.findIndex(([r]) => r === ENTRIES[id].result); };
  return (
    <div className="marks" aria-hidden="true">
      {ALL.map((id, i) => <i key={id} className={`mk ${ENTRIES[id].result}${shown.includes(id) ? "" : " off"}`} style={{ translate: `${((sorted ? place(id) : i * (width / ALL.length)) / width) * 100}cqw 0`, width: `${70 / width}%` }} />)}
    </div>
  );
}
