import { useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { answer, ASK_RACES, files, nameOfPage, setRosters, understand, type Answer, type Plan, type ReportFile } from "../lib/ask";
import { load, type Circuit, type HomeRace } from "../lib/data";
import scores from "../lib/ask-score.json";
import { teamOf } from "../lib/grid";
import { featureLink } from "../lib/route";
import { useSettings } from "../lib/settings";
import type { Runner } from "../lib/trackview";
import { lineUp, RACES, useData } from "../ui/bits";
import { Feature, Loading, useShown, type Shown } from "../ui/Feature";
import { useTrack } from "../ui/useTrack";

const TITLE = "Ask about a race";
/** Examples for visitors. None of them is one of the test questions. */
const TRY: Record<string, string[]> = {
  "2024-sao-paulo": ["Who took the victory?", "How many positions did Verstappen gain?", "Which lap decided the race?", "Who was in the lead on lap 40?", "Who won in Silverstone?"],
  "2025-abu-dhabi": ["Who had the best race pace?", "Russell tyres", "Is it the driver or the car with Verstappen?", "Points for Verstappen", "Why was Norris slow?"],
  "2025-monaco": ["Who was on pole?", "What laps did Hadjar stop on?", "How many times did the lead change?", "Ideal lap of Norris", "Who is the best driver?"],
};
type Reply = { q: string; race: string; plan: Plan | null; why?: string; said?: Answer };
export default function AskRace({ race }: { race: string | null }) {
  const shown = useShown(race), homes = useData<HomeRace[]>("home.json");
  return shown && homes ? <Page key={shown.race.id} {...shown} homes={homes} /> : <Loading race={race} title={TITLE} />;
}

function Page({ race, homes }: Shown & { homes: HomeRace[] }) {
  const [text, type] = useState(""), [reply, set] = useState<Reply | null>(null), [busy, wait] = useState(false), { motion } = useSettings(), box = useRef<HTMLInputElement>(null), title = useRef<HTMLHeadingElement>(null), from = useRef<DOMRect | null>(null), turn = useRef(0);
  useMemo(() => setRosters(homes), [homes]);
  const ask = async (q: string, start: DOMRect) => {
    const me = ++turn.current, plan = understand(q, race.id);
    from.current = start;
    if (plan.kind === null) { wait(false); set({ q, race: race.id, plan: null, why: plan.why }); return; }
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
  const page = reply?.said && nameOfPage(reply.said.page), passed = page?.state === "passed", where = (id: string) => RACES.find(([r]) => r === id)![1];
  return (
    <Feature id="ask" race={race.id} title={TITLE} say="Ask in your own words, in English. The answer comes from the saved results of one of the pages, and links to it. No question leaves your browser."
      facts={[{ value: `${scores.outside.wrong} of ${scores.outside.questions}`, label: "Outside questions that got an answer to another question, before the matching became strict" }, { value: scores.outside.refused, label: "Outside questions that were refused" }, { value: `${scores.right} of ${scores.can}`, label: "Our own questions answered right on the first run" }, { value: scores.wrong, label: "Our own questions answered wrong" }]}
      notes={<details>
        <summary>How a question is matched, and why its check failed</summary>
        <div>
          <p>The page looks for a race, names of drivers and teams, and words that belong to one of {scores.kinds} kinds of answers. Small spelling mistakes are allowed. Each kind of answer has a list of the words it uses. If any other word is left over, except plain grammar such as "the" or "in", the page refuses, because a wrong answer is worse than none. There is no language model and no service behind it.</p>
          <p>The AI assistant that built this page wrote {scores.can + scores.cannot} test questions with their answers before building the matching. On those it did well. That proves little, because the questions were close to what it understands.</p>
          <p>Then another assistant read the matching and wrote {scores.outside.questions} questions, some of them to find weak spots. {scores.outside.wrong} got an answer to another question than the one asked, {scores.outside.answered} were answered, {scores.outside.unclear} were unclear and {scores.outside.refused} were refused. So the check counts as failed.</p>
          <p>The strict rule and more kinds of answers were added after that. Now none of our own questions gets a wrong answer, but we have seen all of them. Only new questions from outside can show whether it is better.</p>
        </div>
      </details>}>
      <div className="chase ask">
        <form className="asking" onSubmit={(e) => { e.preventDefault(); if (text.trim()) void ask(text.trim(), box.current!.getBoundingClientRect()); else box.current?.focus(); }}>
          <label><span className="hide">Your question about {where(race.id)}</span><input ref={box} value={text} onChange={(e) => type(e.target.value)} placeholder="Type a question" maxLength={160} autoComplete="off" enterKeyHint="search" /></label>
          <button className="b" type="submit">Ask</button>
        </form>
        <div className="tries" role="group" aria-label="Examples">{TRY[race.id].map((q) => <button key={q} onClick={(e) => { type(q); void ask(q, e.currentTarget.getBoundingClientRect()); }}>{q}</button>)}</div>
        <div className="diagnose">
          <div className={reply && !reply.said ? "reply no" : "reply"} aria-live="polite" aria-busy={busy}>
            {reply ? <>
              <h2 ref={title}>{reply.q}</h2>
              {reply.said ? <><p className="answer">{reply.said.say}</p>
                <p className="cap source">From the page <b>{page!.name}</b>, {where(reply.race)}. Its check: <b className={passed ? "" : "bad"}>{page!.state}</b>.</p>
                <div className="cta"><a className="b dark" href={featureLink(reply.said.page, reply.race, reply.said.query)}>Open {page!.name}</a></div></>
                : <><p className="answer">I cannot answer that.</p><p className="cap">{reply.why}</p></>}
            </> : <><h2 className="empty">{where(race.id)}</h2><p className="cap">Without a race in the question, it is about {where(race.id)}. You can also ask about {RACES.filter(([id]) => id !== race.id).map(([, n]) => n).join(" or ")}.</p></>}
          </div>
          <Place id={reply?.said ? reply.race : race.id} homes={homes} code={reply?.said?.who ?? null} />
        </div>
      </div>
    </Feature>
  );
}
/** The real circuit of the race that the answer is about, with the driver it names. */
function Place({ id, homes, code }: { id: string; homes: HomeRace[]; code: string | null }) {
  const map = useData<Circuit>(`circuits/${id}.json`), home = homes.find((h) => h.id === id)!, year = ASK_RACES[id].year;
  const cars = useMemo<Runner[]>(() => { const who = code ? lineUp(home.year, home.teams).get(code) : undefined; return who ? [{ code: who.code, team: teamOf(year, who.team), second: who.second, ghost: false, at: 0.02 }] : []; }, [code, home, year]);
  return map ? <Drawn map={map} cars={cars} label={`The circuit of ${ASK_RACES[id].name}`} /> : <div className="field" />;
}
function Drawn({ map, cars, label }: { map: Circuit; cars: Runner[]; label: string }) {
  const nothing = useMemo(() => [], []), none = useMemo(() => new Set<string>(), []), { canvas } = useTrack(map, nothing, none, [48, 34], cars);
  return <div className="field"><canvas ref={canvas} className="plan" role="img" aria-label={label} /></div>;
}
