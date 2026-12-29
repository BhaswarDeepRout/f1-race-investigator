import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { answer, files, instead, knownRaces, nameOfPage, setRosters, understand, type Answer, type Plan, type ReportFile } from "../lib/ask";
import { load, type Circuit, type HomeRace, type Roster } from "../lib/data";
import scores from "../lib/ask-score.json";
import { teamOf } from "../lib/grid";
import { featureLink } from "../lib/route";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { lineUp, useData } from "../ui/bits";
import { nameOfRace } from "../lib/races";
import { personOf } from "../lib/grid";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "Ask about a race";
/** Examples for visitors, about people of this race. None of them is one of the test questions. The last one is refused, and the page says why. */
export function tries({ year, climb, pair, close }: Pick<HomeRace, "year" | "climb" | "pair" | "close">): string[] {
  const last = (c: string) => personOf(year, c).last;
  return ["Who took the victory?", `How many positions did ${last(climb.code)} gain?`, `What laps did ${last(pair[0].code)} stop on?`, `Ideal lap of ${last(close[0])}`, "Who is the best driver?"];
}
const latest = scores.outside.at(-1)!, NTH = ["First", "Second", "Third", "Fourth"];
type Reply = { q: string; race: string; plan: Plan | null; why?: string; near?: string[]; said?: Answer };
export default function AskRace({ race }: { race: string | null }) {
  const shown = useShown(race), homes = useData<Roster[]>("rosters.json");
  return shown && homes ? <Page key={shown.race.id} {...shown} homes={homes} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, homes }: Shown & { homes: Roster[] }) {
  const [text, type] = useState(""), [reply, set] = useState<Reply | null>(null), [busy, wait] = useState(false), { motion } = useSettings(), box = useRef<HTMLInputElement>(null), title = useRef<HTMLHeadingElement>(null), from = useRef<DOMRect | null>(null), turn = useRef(0);
  useMemo(() => setRosters(homes), [homes]);
  const ask = async (q: string, start: DOMRect) => {
    const me = ++turn.current, plan = understand(q, race.id);
    from.current = start;
    if (plan.kind === null) { wait(false); set({ q, race: race.id, plan: null, why: plan.why, near: instead(q, race.id) }); return; }
    wait(true);
    try {
      const [report, file] = await Promise.all([load<ReportFile>(`races/${plan.race}-report.json`), files(plan).length ? load<unknown>(files(plan)[0]) : null]);
      if (me === turn.current) { set({ q, race: plan.race, plan, said: answer(plan, report, file) }); wait(false); }
    } catch (e) {
      console.error(e);
      if (me === turn.current) { set({ q, race: plan.race, plan: null, why: "The results could not be loaded. Please try again." }); wait(false); }
    }
  };
  // The question moves from where it was asked to where it is the title of its answer.
  useLayoutEffect(() => {
    const a = from.current, to = title.current;
    from.current = null;
    if (reply && to) to.parentElement!.scrollIntoView({ block: "nearest", behavior: motion ? "smooth" : "instant" });
    if (!reply || !a || !to || !motion) return;
    const b = to.getBoundingClientRect(), k = Math.min(1, a.height / Math.max(1, b.height));
    const run = to.animate([{ transform: `translate(${a.left - b.left}px, ${a.top - b.top}px) scale(${k})`, opacity: 0.6 }, { transform: "none", opacity: 1 }], { duration: 620, easing: "cubic-bezier(0.3, 0.8, 0.3, 1)" });
    return () => run.cancel();
  }, [reply, motion]);
  useEffect(() => () => { turn.current++; }, []);
  const page = reply?.said && nameOfPage(reply.said.page), passed = page?.state === "passed", where = (id: string) => nameOfRace(id)!;
  const examples = <div className={reply ? "tries instead" : "tries first"} role="group" aria-label="Examples">{tries(race).map((q) => <button key={q} onClick={(e) => { type(q); void ask(q, e.currentTarget.getBoundingClientRect()); }}>{q}</button>)}</div>;
  return (
    <Feature id="ask" race={race.id} title={TITLE} say="Ask in your own words, in English. The answer comes from the saved results of one of the pages, and links to it. No question leaves your browser."
      facts={[{ value: `${latest.answered} of ${latest.questions}`, label: "Outside questions answered right in the last test" }, { value: `${latest.wrong} of ${latest.questions}`, label: `Wrong answers in the last test. In the first there were ${scores.outside[0].wrong}` }, { value: `${latest.refused} of ${latest.questions}`, label: `Refused in the last test. ${latest.no_answer} of them have no answer in our data` }]}
      notes={<details>
        <summary>How a question is matched, and the four tests with outside questions</summary>
        <div>
          <p>The page looks for a race, names of drivers and teams, and words that belong to one of {scores.kinds} kinds of answers. Small spelling mistakes are allowed. Each kind of answer has a list of the words it uses. If any other word is left over, except plain grammar such as "the" or "in", the page refuses, because a wrong answer is worse than none. There is no language model and no service behind it.</p>
          <p>The AI assistant that built this page wrote {scores.can + scores.cannot} test questions with their answers before building the matching. On those it did well. That proves little, because the questions were close to what it understands.</p>
          <table>
            <thead><tr><th scope="col">Questions from outside</th><th scope="col">Right</th><th scope="col">Wrong</th><th scope="col">Unclear</th><th scope="col">Refused</th></tr></thead>
            <tbody>{scores.outside.map((t, i) => <tr key={i}><th scope="row">{NTH[i]} test, {t.questions} questions</th><td>{t.answered}</td><td>{t.wrong}</td><td>{t.unclear}</td><td>{t.refused}</td></tr>)}</tbody>
          </table>
          <p>Another AI assistant wrote all four sets. No real visitor has tested this page yet. For the first set the assistant had read the matching and looked for weak spots. The strict rule came after it. The other three were written without looking at the matching, the last one by an assistant that knew the earlier questions.</p>
          <p>After each of the first three tests we added kinds of answers for questions that were refused. In the fourth, {latest.answered} of the {latest.questions - latest.no_answer} questions that have an answer in our data got one, and {latest.wrong || "none"} got a wrong one. The rule for a pass was at least half, and at most 3 wrong. Nothing was added after it, so this is the score of the page as it is.</p>
        </div>
      </details>}>
      <div className="chase ask">
        <form className="asking" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void ask(text.trim(), box.current!.getBoundingClientRect()); else box.current?.focus(); }}>
          <label><span className="hide">Your question about {where(race.id)}</span><input ref={box} value={text} onChange={(e) => type(e.target.value)} placeholder="Type a question" maxLength={160} autoComplete="off" enterKeyHint="search" /></label>
          <button className="b" type="submit">Ask</button>
        </form>
        <div className="diagnose">
          <div className={reply && !reply.said ? "reply no" : "reply"} aria-live="polite" aria-busy={busy}>
            {reply ? <>
              <h2 ref={title}>{reply.q}</h2>
              {reply.said ? <><p className="answer">{reply.said.say}</p>
                <p className="cap source">From the page <b>{page!.name}</b>, {where(reply.race)}. Its check: <b className={passed ? "" : "bad"}>{page!.state}</b>.</p>
                <div className="cta"><a className="b dark" href={featureLink(reply.said.page, reply.race, reply.said.query)}>Open {page!.name}</a></div>
                <p className="cap or">Or try one of these:</p>{examples}</>
                : <><p className="answer">{reply.why}</p>
                  {!!reply.near?.length && <><p className="cap">You could ask one of these instead:</p><div className="tries instead" role="group" aria-label="Questions with an answer">{reply.near.map((q) => <button key={q} onClick={(e) => { type(q); void ask(q, e.currentTarget.getBoundingClientRect()); }}>{q}</button>)}</div></>}</>}
            </> : <><h2 className="empty">{where(race.id)}</h2><p className="cap">Without a race in the question, it is about {where(race.id)}. You can also name another race: this page knows {knownRaces()}. Type a question, or start with one of these:</p>{examples}</>}
          </div>
          <Place id={reply?.said ? reply.race : race.id} homes={homes} code={reply?.said?.who ?? null} />
        </div>
      </div>
    </Feature>
  );
}
/** The real circuit of the race that the answer is about, with the driver it names. */
function Place({ id, homes, code }: { id: string; homes: Roster[]; code: string | null }) {
  const map = useData<Circuit>(`circuits/${id}.json`), home = homes.find((h) => h.id === id)!, { year } = home;
  const cars = useMemo<Runner[]>(() => { const who = code ? lineUp(home.year, home.teams).get(code) : undefined; return who ? [{ code: who.code, team: teamOf(year, who.team), second: who.second, ghost: false, at: 0.02 }] : []; }, [code, home, year]);
  return map ? <Drawn map={map} cars={cars} label={`The circuit of ${nameOfRace(id)}`} /> : <div className="field" />;
}
function Drawn({ map, cars, label }: { map: Circuit; cars: Runner[]; label: string }) {
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(map, nothing, none, [48, 34], cars);
  return <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={label} /></div>;
}
