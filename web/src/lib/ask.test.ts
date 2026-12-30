import { readFileSync } from "node:fs";
import { beforeAll, describe, expect, it } from "vitest";
import { LIST } from "./races";
import { answer, askRaces, files, instead, mistakes, setRaces, setRosters, understand, type Kind, type Plan, type ReportFile } from "./ask";

const read = (p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8"));
const SP = "2024-sao-paulo", MO = "2025-monaco", AD = "2025-abu-dhabi";
const say = (p: Plan) => answer(p, read(`races/${p.race}-report.json`) as ReportFile, files(p).length ? read(files(p)[0]) : null);
/** The questions were written when the app had three races. "Who won in Silverstone?" had no answer then. */
const THREE = [SP, AD, MO];
beforeAll(() => { setRosters(read("rosters.json")); setRaces(LIST.filter((r) => THREE.includes(r.id))); });

/** Sentences for building the matching. The 60 test questions are others, and are only scored by scripts/101_check_questions.mjs. */
const SAID: [string, string, Kind, string, string | null][] = [
  ["who took the victory at yas marina?", SP, "winner", AD, null], ["Did Norris win in Monaco?", SP, "place", MO, "NOR"], ["Who came first?", MO, "winner", MO, null],
  ["Name the top three of the Monaco race", AD, "podium", MO, null], ["In which position did George Russell end up in Interlagos?", AD, "place", SP, "RUS"], ["albon result", MO, "place", MO, "ALB"],
  ["which place did sainz get", AD, "place", AD, "SAI"], ["Who was on pole in São Paulo?", AD, "grid", SP, null], ["Where did Tsunoda start?", MO, "grid", MO, "TSU"], ["starting place of leclerc in abu dhabi", SP, "grid", AD, "LEC"],
  ["Which cars did not finish in Brazil?", AD, "retired", SP, null], ["list of retirements", MO, "retired", MO, null], ["What was the quickest lap in Brazil?", MO, "fastest", SP, null], ["number of laps in abu dhabi", MO, "laps", AD, null],
  ["What laps did Hadjar stop on?", MO, "stops", MO, "HAD"], ["russell tyres in abu dhabi", MO, "stops", AD, "RUS"], ["When was Bearman in the pits in Brazil?", AD, "stops", SP, "BEA"], ["fastest pit crew in abu dhabi", SP, "crew", AD, null],
  ["Who had the best race pace?", SP, "pace", SP, null], ["Who was the fastest driver at Monaco?", AD, "pace", MO, null], ["Albon against Sainz at Monaco", AD, "mates", MO, "Williams"], ["Who was quicker, Hamilton or Russell in Brazil?", AD, "mates", SP, "Mercedes"],
  ["gap between the alpine team mates", SP, "mates", SP, "Alpine"], ["Who profited from the safety car in São Paulo?", AD, "luck", SP, null], ["Was Alonso unlucky with the safety car?", SP, "luck", SP, "ALO"], ["How many red flags were there in Brazil?", AD, "flags", SP, null],
  ["laps behind the safety car", SP, "flags", SP, null], ["How many overtakes did Verstappen make in Brazil?", AD, "passes", SP, "VER"], ["who overtook the most cars", AD, "passes", AD, null], ["key moment of the race in monaco", AD, "turning", MO, null],
  ["Which lap decided the race?", SP, "turning", SP, null], ["Whose lap times were deleted in Abu Dhabi?", MO, "limits", AD, null], ["who left the track most often", MO, "limits", MO, null], ["Did McLaren get faster over the season?", AD, "change", AD, "McLaren"],
  ["new parts on the aston martin", SP, "change", SP, "Aston Martin"], ["errors of stroll in monaco", AD, "mistakes", MO, "STR"], ["Who made mistakes?", AD, "mistakes", AD, null], ["ideal lap of norris", MO, "perfect", MO, "NOR"], ["best sectors of Hamilton in Abu Dhabi", MO, "perfect", AD, "HAM"],
  ["Is the Williams good on the straights?", AD, "strengths", AD, "Williams"], ["red bull weakness in monaco", AD, "strengths", MO, "Red Bull Racing"], ["Was it wet in Brazil?", AD, "weather", SP, null], ["weather monaco", SP, "weather", MO, null],
  ["Who won the championship in 2024?", AD, "standings", SP, null], ["points of piastri this season", MO, "standings", MO, "PIA"], ["when was the crossover to inters", SP, "switch", SP, null], ["Is the Ferrari reliable?", MO, "reliability", MO, "Ferrari"],
  ["Is it the driver or the car with Verstappen?", AD, "split", AD, "VER"],
  // answers added on 27 December 2026
  ["Who was third at Monaco?", AD, "finisher", MO, null], ["p5 in brazil", MO, "finisher", SP, null], ["who finished last in abu dhabi", MO, "last", AD, null], ["Who climbed the most places in Monaco?", AD, "gained", MO, null], ["places won by hulkenberg", AD, "gained", AD, "HUL"],
  ["laps led by piastri", AD, "led", AD, "PIA"], ["Who was in the lead on lap 10 in Brazil?", AD, "leader", SP, null], ["Which lap did Piastri take the lead?", AD, "lead", AD, "PIA"], ["How many times did the lead change?", MO, "lead", MO, null],
  ["Points for Hadjar in Monaco", AD, "points", MO, "HAD"], ["How many points did Ferrari get in Monaco?", AD, "points", MO, "Ferrari"], ["How many races did Piastri win this season?", AD, "wins", AD, "PIA"], ["Who has the most victories in 2024?", AD, "wins", SP, null], ["Williams wins in 2025", MO, "wins", MO, "Williams"],
  ["best lap of alonso", MO, "own-lap", MO, "ALO"], ["What was the longest pit stop in Brazil?", AD, "slowest-stop", SP, null], ["Who was passed most often?", SP, "overtaken", SP, null], ["number of overtakes in monaco", AD, "all-passes", MO, null], ["constructors standings 2024", AD, "teams", SP, null],
  ["Where did Williams finish in the championship?", AD, "teams", AD, "Williams"], ["Who gained most on the first lap?", AD, "start", AD, null], ["Did Albon finish before Sainz?", AD, "order", AD, "ALB"], ["Where did the Alpines finish?", MO, "team-place", MO, "Alpine"], ["Hamilton Ferrari result", MO, "place", MO, "HAM"],
  // answers added after the second set of outside questions
  ["Where did Gasly start and finish in Brazil?", AD, "journey", SP, "GAS"], ["Who overtook Hadjar?", AD, "passed-by", AD, "HAD"], ["Which drivers did Stroll pass in Monaco?", AD, "passed-who", MO, "STR"], ["Who did Norris overtake?", AD, "passed-who", AD, "NOR"], ["Who was Hadjar overtaken by?", AD, "passed-by", AD, "HAD"],
  ["When was the final stop of Leclerc?", MO, "last-stop", MO, "LEC"], ["Which compound did Tsunoda end the race on?", MO, "last-tyre", MO, "TSU"], ["Which drivers made two pit stops?", AD, "stop-count", AD, null], ["Who pitted last in Monaco?", AD, "last-pitter", MO, null], ["Who ran the soft tyre?", MO, "users", MO, null],
  ["Which driver dropped the most positions?", MO, "lost", MO, null], ["How many podiums did Norris get?", AD, "podiums", AD, "NOR"], ["Most podiums in 2024?", AD, "podiums", SP, null], ["Who scored the most points in Monaco?", AD, "most-points", MO, null], ["Who was in front after the red flag?", SP, "after-flag", SP, null],
  ["Did Colapinto get lap times deleted for track limits?", AD, "limits", AD, "COL"], ["russell", MO, "place", MO, "RUS"], ["Tell me about Ocon", SP, "place", SP, "OCO"], ["Ferrari", MO, "team-place", MO, "Ferrari"],
  // small spelling mistakes
  ["versatppen result", AD, "place", AD, "VER"], ["who won in monacco", AD, "winner", MO, null], ["overtaks of stroll", AD, "passes", AD, "STR"], ["pit stops of picastri", AD, "stops", AD, "PIA"], ["turning piont", MO, "turning", MO, null],
];
const REFUSED: [string, string][] = [
  ["Will Norris win again?", AD], ["Who won in Silverstone?", AD], ["Where did Senna finish?", MO], ["Who won in 2019?", SP], ["Who won Monaco 2024?", AD], ["Who is the best driver?", AD], ["Was the penalty fair?", SP], ["What did the engineer tell Hamilton?", AD],
  ["What is the salary of Hamilton?", AD], ["Where did Ocon finish at Monaco 2021?", AD], ["Where did Bottas finish?", AD], ["Lewis Verstappen position", AD], ["Lando Leclerc result", MO], ["hello", AD], ["", AD], ["who is george clooney", MO], ["Why did Alonso stop?", MO],
  ["How tall is Tsunoda?", AD], ["What is the population of Monaco?", MO], ["When did they pit?", AD], ["Who won the football match?", AD], ["qualcosa", AD], ["Compare Norris and Verstappen", AD], ["How much did the car cost?", AD], ["Who is married to Leclerc?", MO],
  // a word that carries meaning is left over, so the answer would be to another question
  ["Who nearly won?", AD], ["When did Norris overtake?", AD], ["Who won the second stint?", AD], ["What was the slowest lap?", AD], ["When did Hamilton finish?", AD],
  ["Where was Hamilton on lap 10?", AD], ["Where did Hamilton finish in qualifying?", AD], ["Who led the championship?", AD], ["Who made the fewest overtakes?", AD], ["Who had the worst start?", AD], ["Who won the sprint?", SP], ["Who was unlucky with the safety car?", SP],
  ["Who caused the red flag?", SP], ["Who was leading when the red flag came out?", SP], ["Who won the championship in Brazil?", AD], ["Who won Monaco and Abu Dhabi?", AD], ["Who won in 2025?", AD], ["What was Norris's first stop?", MO], ["Is Ferrari faster than McLaren?", MO],
  ["Was Ferrari faster in Monaco?", AD], ["Did Norris break the lap record?", MO], ["Hamilton McLaren result", MO], ["When did Norris lose the lead?", MO], ["Who won with the most laps led?", MO], ["top 5", MO], ["How much is the car?", MO], ["Which race did Norris win?", AD], ["Who are the Ferrari drivers?", AD],
  // words that turn one of the new answers into another question
  ["Who lost the most places at the start?", AD], ["Who passed Hamilton on lap 5?", AD], ["Who did Hamilton pass on the last lap?", AD], ["What tyre did Norris end the first stint on?", AD], ["Who led after the first red flag?", SP], ["Who used soft tyres at the end?", MO], ["Who used soft and hard tyres?", MO],
  ["How many drivers did not make two stops?", MO], ["Who made the last two stops?", MO], ["How many podiums did Norris get before Monaco?", AD], ["What position did Norris start and end lap 1?", AD],
  ["Who won the last race?", AD], ["Did Norris win by much?", MO], ["How many Ferraris finished?", MO], ["Did Norris get a point for the fastest lap?", SP], ["Who won after the safety car?", SP], ["Who won on hard tyres?", AD], ["Did Norris win from pole?", MO], ["Which team won the race?", AD], ["Who did not start?", SP],
];

describe("ask about a race", () => {
  it.each(SAID)("understands: %s", (q, open, kind, race, who) => {
    expect(understand(q, open)).toMatchObject({ kind, race, who });
  });
  it.each(REFUSED)("cannot answer: %s", (q, open) => {
    const a = understand(q, open);
    expect(a.kind).toBeNull();
    expect((a as { why: string }).why).toMatch(/[.?]$/);
    // the way a person would say it
    expect((a as { why: string }).why).not.toMatch(/do not|cannot|did not|does not|means here|no answer that fits/);
    // and three questions that do have an answer, about the same driver, team and race
    const near = instead(q, open), plans = near.map((x) => understand(x, open));
    expect(new Set(near).size).toBe(3);
    for (const p of plans) { expect(p.kind).not.toBeNull(); expect(say(p as Plan).say).toMatch(/[.!]$/); }
  });
  it("suggests questions about the same driver, team and race", () => {
    const at = (q: string, open: string) => instead(q, open).map((x) => understand(x, open) as Plan);
    for (const [q, open, race, who] of [["Did Norris get a penalty?", AD, AD, "NOR"], ["what happened to alonso", MO, MO, "ALO"], ["Which engine did Russell have in Brazil?", AD, SP, "RUS"], ["Was Ferrari angry in Monaco?", AD, MO, "Ferrari"]]) for (const p of at(q, open)) expect(p).toMatchObject({ race, who });
    expect(instead("Did Norris get a penalty?", AD)[0]).toBe("Did Norris exceed track limits?");
    expect(instead("Verstappen vs Norris", AD)[0]).toBe("Did Verstappen finish ahead of Norris?");
    expect(instead("What was the temperature?", AD)[0]).toBe("Did it rain?");
    expect((understand("Did Norris get a penalty?", AD) as { why: string }).why).toBe("I can't tell you about penalties yet.");
  });
  it("every question it can suggest has an answer, in every race", () => {
    const src = readFileSync("src/lib/ask.ts", "utf8"), all = [...src.matchAll(/\["([^"]+\?)", "/g)].map((m) => m[1]);
    expect(all.length).toBeGreaterThan(45);
    for (const race of askRaces().map((r) => r.id)) for (const q of all) {
      const p = understand(q.replace("{d}", race === SP ? "Gasly" : "Hadjar").replace("{t}", "Ferrari"), race);
      expect(p.kind, `${race} ${q}`).not.toBeNull();
      expect(say(p as Plan).say).toMatch(/[.!]$/);
    }
  });
  it("reports no start, stop or lap for a driver who did not start", () => {
    const ask = (q: string) => say(understand(q, SP) as Plan).say;
    for (const q of ["Did Stroll start the race?", "Where did Albon start?", "When did Stroll pit?", "How many places did Albon gain?", "How many laps did Stroll lead?", "Where did Stroll start and finish?", "Who passed Albon?", "Best lap of Stroll"]) {
      expect(ask(q)).toMatch(/^(Stroll|Albon) did not start in São Paulo 2024 \(.+\), so there is (no start|nothing) to report\.$/);
    }
    expect(ask("Who started tenth?")).toBe("Nobody started 10th in São Paulo 2024. That place belonged to Stroll, who did not start (accident).");
    expect(ask("stroll result")).toBe("Stroll did not start (accident) in São Paulo 2024.");
  });
  it("answers the questions of the second outside set that the results can answer", () => {
    const ask = (q: string, open: string) => { const p = understand(q, open); return p.kind ? say(p).say : `refused: ${p.why}`; };
    for (const [q, open, holds] of [["who was on pole for this one", SP, "Norris started 1st"], ["What position did Max start in and where did he end up?", SP, "Verstappen started 17th and finished 1st"], ["Who passed Hamilton?", AD, "Nobody overtook Hamilton"],
      ["Were there any overtakes at all?", MO, "Russell passed Albon on lap 48 and Stroll passed Hülkenberg on lap 76"], ["Who led after the red flag?", SP, "Ocon was in the lead at the end of lap 33"], ["Which lap did Norris make his last stop?", AD, "on lap 40"],
      ["What tyre did Verstappen finish on?", AD, "hard tyres"], ["Who did three stops?", MO, "Russell and Bortoleto made 3 pit stops"], ["Who was the last driver to pit?", MO, "Verstappen made the last pit stop in Monaco 2025, on lap 77"], ["which drivers used the full wet tyres", SP, "Tsunoda, Lawson, Pérez, Zhou and Hülkenberg"],
      ["Who lost the most places?", AD, "Hadjar lost the most places in Abu Dhabi 2025: 8"], ["How many positions did Russell lose on lap 1?", SP, "Russell started 2nd and was 1st after lap 1"], ["How many podiums did Piastri get in 2025?", AD, "Piastri took 16 podiums in 2025"],
      ["Who got the most points in Abu Dhabi?", AD, "Verstappen scored the most points in Abu Dhabi 2025: 25"], ["Did Verstappen exceed track limits?", AD, "Verstappen had 2 lap times deleted"], ["Who did Russell overtake?", MO, "Albon on lap 48"], ["gasly", SP, "Gasly finished 3rd"]]) expect(ask(q, open)).toContain(holds);
  });
  it("answers the questions of the third outside set that the results can answer", () => {
    const ask = (q: string, open: string) => { const p = understand(q, open); return p.kind ? say(p).say : `refused: ${p.why}`; };
    for (const [q, open, holds] of [["Who finished behind Gasly?", SP, "Russell finished directly behind Gasly in São Paulo 2024: Russell was 4th and Gasly 3rd. In all, 12"], ["Who finished just ahead of Hadjar?", MO, "Hamilton finished directly ahead of Hadjar"], ["Was Piastri second or third?", AD, "Piastri finished 2nd"],
      ["Did Ocon ever lead?", SP, "Ocon led "], ["For how many laps was Ocon first?", SP, "Ocon led "], ["How many times did Piastri lead?", AD, "Piastri was in the lead once in Abu Dhabi 2025: from lap 24 to lap 40"], ["Who led at half distance?", MO, "at the end of lap 39 of 78"],
      ["Did Verstappen start in the top ten?", SP, "Verstappen started 17th"], ["Which drivers started on the hard tyre?", AD, "Piastri"], ["Did anyone use soft tyres?", MO, "soft tyres in Monaco 2025"], ["How old were Norris's tyres at the end?", AD, "had done 18 laps of this race"],
      ["Did Leclerc stop once or twice?", AD, "Leclerc started on medium tyres and made 2 pit stops"], ["Who stopped only once?", AD, "made 1 pit stop in Abu Dhabi"], ["When was the first pit stop?", MO, "The first pit stop"], ["How many pit stops were there altogether?", MO, "pit stops in Monaco 2025, by "],
      ["Did Hamilton overtake anyone?", SP, "Hamilton made "], ["Who moved up the most?", AD, "gained the most places"], ["Biggest loser of the race", MO, "lost the most places"], ["Which team scored the most points this year?", AD, "McLaren won the teams' championship in 2025 with 833 points"],
      ["What did Hamilton score in this race?", AD, "Hamilton scored 4 points"], ["Did both Alpines finish on the podium?", SP, "Alpine in São Paulo 2024: "], ["Which Ferrari was faster?", AD, "Leclerc"], ["How much faster was Norris than Piastri?", AD, "Norris"], ["Who had the second fastest lap?", MO, "Russell had the 2nd fastest best lap in Monaco 2025: 1:13.405, on lap 74"],
      ["How quick was Stroll's best lap?", AD, "The best race lap of Stroll"], ["Which cars crashed?", SP, "Sainz (accident) and Colapinto (accident)"], ["How many cars started?", SP, "18 cars started"], ["Which team improved the most?", AD, "Kick Sauber got 0.50% of a lap quicker"]]) expect(ask(q, open), q).toContain(holds);
    // what the saved results do not hold is refused with the real reason
    for (const [q, open, why] of [["How many poles did Verstappen take in 2025?", AD, "not the poles of a whole season"], ["How long did the race take?", MO, "only how many laps it had"], ["why did gasly retire", MO, "but not why"], ["Did the rain help Verstappen?", SP, "refused"], ["Who was the best rookie?", AD, "refused"], ["Will Hamilton win a race next year?", AD, "look ahead"],
      ["How old were Norris's tyres on lap 20?", AD, "how old one driver's tyres were at the end"], ["How old are the tyres?", AD, "how old one driver's tyres"], ["How old is Norris?", AD, "people's lives"], ["Who was second or third?", AD, "refused"], ["How many laps was Norris second?", AD, "who was first on each lap"], ["When was the second pit stop?", MO, "first and the last pit stop"],
      ["Who stopped more than once?", AD, "refused"], ["Who finished behind Hamilton in qualifying?", AD, "refused"], ["Did Norris finish second or third in the pits?", AD, "refused"], ["Who led after half of the stops?", AD, "refused"], ["Which cars crashed on lap 1?", SP, "refused"], ["Which Ferrari was faster in the corners?", AD, "refused"]]) expect(ask(q, open), q).toMatch(new RegExp(`^refused.*${why === "refused" ? "" : why}`));
  });
  it("answers every kind for every race, driver and team in whole sentences", () => {
    let n = 0;
    for (const race of askRaces().map((r) => r.id)) {
      const home = read("rosters.json").find((r: { id: string }) => r.id === race), report = read(`races/${race}-report.json`) as ReportFile, people = Object.keys(home.teams), teams = [...new Set(Object.values(home.teams))] as string[];
      const plans: Plan[] = [...(["winner", "podium", "grid", "retired", "fastest", "laps", "crew", "pace", "luck", "flags", "passes", "turning", "limits", "mistakes", "weather", "standings", "switch", "split", "last", "gained", "led", "lead", "teams", "wins", "slowest-stop", "overtaken", "all-passes", "start", "last-pitter", "lost", "podiums", "most-points", "after-flag", "first-pitter", "all-stops", "crashed", "entries", "improved"] as Kind[]).map((kind) => ({ kind, race, who: null })), { kind: "leader", race, who: null, half: true },
        ...(["place", "grid", "stops", "luck", "passes", "mistakes", "perfect", "standings", "split", "gained", "led", "lead", "points", "wins", "own-lap", "start", "journey", "passed-by", "passed-who", "last-stop", "last-tyre", "limits", "podiums", "behind", "ahead", "spells", "tyre-age"] as Kind[]).flatMap((kind) => people.map((who) => ({ kind, race, who }))), ...(["change", "strengths", "reliability", "mates", "teams", "points", "wins", "team-place", "podiums"] as Kind[]).flatMap((kind) => teams.map((who) => ({ kind, race, who }))),
        ...(["S", "M", "H", "I", "W"] as const).flatMap((tyre) => (["users", "starters"] as Kind[]).map((kind) => ({ kind, race, who: null, tyre }))), ...(["finisher", "grid", "leader", "standings", "teams", "stop-count", "nth-lap"] as Kind[]).flatMap((kind) => [1, 2, 9, 20, 77].map((n) => ({ kind, race, who: null, n }))), ...people.map((who, i) => ({ kind: "order" as Kind, race, who, also: people[(i + 7) % people.length] }))];
      for (const p of plans) {
        const a = answer(p, report, files(p).length ? read(files(p)[0]) : null);
        expect(a.say, JSON.stringify(p)).toMatch(/^[A-Z0-9ÉÜ].*[.!]$/s);
        expect(a.say, JSON.stringify(p)).not.toMatch(/undefined|NaN|null|Infinity|\bhe\b|\bshe\b|\bhis\b|\bher\b/);
        n++;
      }
    }
    expect(n).toBeGreaterThan(600);
  });
  it("counts one swapped pair of letters as one mistake", () => {
    expect([mistakes("leclerc", "lecelrc"), mistakes("monaco", "monacco"), mistakes("a", "a")]).toEqual([1, 1, 0]);
  });
  it("gives the season of the race that is asked about", () => {
    expect(say({ kind: "standings", race: SP, who: null }).say).toBe("Verstappen became champion in 2024 with 437 points, ahead of Norris with 374.");
    expect(say({ kind: "standings", race: AD, who: null }).say).toBe("Norris became champion in 2025 with 423 points, ahead of Verstappen with 421.");
  });
  it("answers the question that was asked, not one that sounds like it", () => {
    const ask = (q: string, open: string) => { const p = understand(q, open); return p.kind ? say(p).say : `refused: ${p.why}`; };
    expect(ask("How many positions did Verstappen gain?", SP)).toBe("Verstappen gained 16 places in São Paulo 2024: started 17th and finished 1st.");
    expect(ask("Verstappen points in Abu Dhabi", SP)).toBe("Verstappen scored 25 points in Abu Dhabi 2025.");
    expect(ask("How many points did Verstappen score?", AD)).toBe("Verstappen scored 25 points in Abu Dhabi 2025, and 421 points in the whole 2025 season.");
    expect(ask("How many points did Verstappen score in 2025?", AD)).toBe("Verstappen finished 2nd in the 2025 season with 421 points. Norris became champion with 423.");
    expect(ask("ocon points brazil", AD)).toBe("Ocon scored 18 points in São Paulo 2024, without the sprint.");
    expect(ask("McLaren points in the 2025 season", AD)).toBe("McLaren won the teams' championship in 2025 with 833 points, ahead of Mercedes with 469.");
    expect(ask("How many victories did Verstappen have this season?", AD)).toBe("Verstappen won 8 Grands Prix in 2025.");
    expect(ask("How many laps did Verstappen lead?", AD)).toBe("Verstappen led 41 of 58 laps in Abu Dhabi 2025.");
    expect(ask("On which lap did Verstappen take the lead?", SP)).toBe("Verstappen took the lead on lap 43 from Ocon in São Paulo 2024.");
    expect(ask("fastest lap of verstappen", AD)).toBe("The best race lap of Verstappen in Abu Dhabi 2025 was 1:27.625, on lap 39. The fastest lap of the race was 1:26.725, by Leclerc.");
    expect(ask("Slowest pit stop?", AD)).toContain("Alonso's on lap 16");
  });
  it("holds only grammar in the list of harmless words", () => {
    const src = readFileSync("src/lib/ask.ts", "utf8"), harmless = /const GRAMMAR = "([^"]+)"/.exec(src)![1].split(" ");
    for (const w of "not no never won win lost lose gained led total most least first last second slowest fastest team teams how many much when where why who which what before after without only than behind ahead start lap laps points".split(" ")) expect(harmless).not.toContain(w);
    expect(harmless.length).toBeLessThan(65);
  });
  it("never treats a test question as an example to learn from", () => {
    const test = new Set((JSON.parse(readFileSync("../configs/questions.json", "utf8")).questions as { q: string }[]).map((x) => x.q.toLowerCase()));
    expect([...SAID, ...REFUSED].filter(([q]) => test.has(q.toLowerCase()))).toEqual([]);
  });
});
