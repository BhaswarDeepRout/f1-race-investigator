import { useEffect, useState } from "react";
import { FACTS, NOT_A_TEST } from "../lib/facts";
import { afterTheTest, ALL, count, ENTRIES, GROUPS, nameOf, word, type Id, type Result } from "../lib/groups";
import { featureLink, type Group } from "../lib/route";
import { raceOf, raceOfDay } from "../lib/races";
import { recall, useSettings } from "../lib/settings";
import { Longer, useWide } from "../ui/Longer";
import { Mark } from "../ui/Mark";

const RESULTS: [Result, string, string][] = [["passed", "Passed", "passed"], ["failed", "Failed", "failed"], ["few", "Too few cases", "had too few cases to tell"], ["artificial", "Artificial only", "could be tried on artificial faults only"]];
const facts = (answer: string) => Object.values(FACTS).filter((f) => f.answer === answer).length;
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
          <p>The season 2026 was kept back and used once, after everything was frozen. Of the {word(t.had)} features that had passed before and were in that test, {word(t.held)} held, {word(t.failed)} failed and {word(t.few)} had too few cases. The other {word(t.others)} with "passed" were not in it.{t.lost.map((id) => <span key={id}> One of them, {ENTRIES[id].name}, lost it later. {ENTRIES[id].lost}</span>)}</p>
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
      <section className="in block checks-table facts-table">
        <h2>The other {word(Object.keys(FACTS).length)}, held against facts of 2026</h2>
        <div className="explain">
          <p>{NOT_A_TEST} The rules were written before any result, and the check ran once.</p>
          <p>{big(word(facts("agrees")))} agree, {word(facts("does not agree"))} do not agree and {word(facts("too few to tell"))} had too few cases to tell. An answer covers only the part for which another source has a fact.</p>
        </div>
        <table role="table">
          <caption className="hide">The features that were not in the locked test, with what each was held against in 2026 and what came out</caption>
          <thead role="rowgroup"><tr role="row">{["Feature", "Against facts of 2026", "Held against", "What came out"].map((h) => <th key={h} role="columnheader" scope="col">{h}</th>)}</tr></thead>
          <tbody role="rowgroup">{ALL.filter((id) => FACTS[id]).map((id) => (
            <tr key={id} role="row" className={FACTS[id].answer === "agrees" ? "passed" : FACTS[id].answer === "does not agree" ? "failed" : "few"}>
              <th role="rowheader" scope="row"><a href={featureLink(id, race)}>{ENTRIES[id].name}</a><small>Its check: {ENTRIES[id].state}</small></th>
              <td role="cell" className="res"><b><Mark of={FACTS[id].answer === "agrees" ? "passed" : FACTS[id].answer === "does not agree" ? "failed" : "few"} />{big(FACTS[id].answer)}</b></td>
              <td role="cell" data-on="Held against"><Longer about={`${ENTRIES[id].name}, held against`} text={FACTS[id].against} /></td>
              <td role="cell" data-on="What came out"><Longer about={`${ENTRIES[id].name}, what came out`} text={FACTS[id].said} /></td>
            </tr>))}</tbody>
        </table>
      </section>
    </>
  );
}

function Row({ id, race }: { id: Id; race: string }) {
  const f = ENTRIES[id], name = RESULTS.find(([r]) => r === f.result)![1], said = f.state.toLowerCase() !== name.toLowerCase() && f.state;
  // On a phone a row begins with its result of 2026. The older numbers and the limit come with a tap.
  const whole = useWide(), [open, set] = useState(false), all = whole || open;
  return (
    <tr role="row" className={f.result}>
      <th role="rowheader" scope="row"><a href={featureLink(id, race)}>{f.name}</a><small>{f.group}</small></th>
      <td role="cell" className="res"><b><Mark of={f.result} />{name}</b>{said && <small>{big(said)}</small>}</td>
      {all && <td role="cell" data-on="On 2024 and 2025">{f.brief}</td>}
      <td role="cell" data-on="On 2026, used once">{f.tests ? <>{!f.tests.locked.startsWith("no verdict") && <b className="then">{big(f.tests.locked)}. </b>}{f.tests.line}</> : <span className={ENTRIES[id].lost ? undefined : "quiet"}>Not in the locked test. {ENTRIES[id].lost ?? <>Against facts of 2026: {FACTS[id].answer}.</>}</span>}</td>
      {all && <td role="cell" data-on="Main limit">{f.limit}</td>}
      {!whole && <td role="cell" className="tap"><button className="more" aria-expanded={open} onClick={() => set(!open)}>{open ? "Less" : "2024, 2025 and its limit"}<span className="hide"> of {f.name}</span></button></td>}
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
