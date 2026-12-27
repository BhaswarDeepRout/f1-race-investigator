import { readFileSync } from "node:fs";
import { beforeAll, describe, expect, it } from "vitest";
import { answer, ASK_RACES, files, mistakes, setRosters, understand, type Kind, type Plan, type ReportFile } from "./ask";

const read = (p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8"));
const SP = "2024-sao-paulo", MO = "2025-monaco", AD = "2025-abu-dhabi";
const say = (p: Plan) => answer(p, read(`races/${p.race}-report.json`) as ReportFile, files(p).length ? read(files(p)[0]) : null);
beforeAll(() => setRosters(read("home.json")));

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
  // small spelling mistakes
  ["versatppen result", AD, "place", AD, "VER"], ["who won in monacco", AD, "winner", MO, null], ["overtaks of stroll", AD, "passes", AD, "STR"], ["pit stops of picastri", AD, "stops", AD, "PIA"], ["turning piont", MO, "turning", MO, null],
];
const REFUSED: [string, string][] = [
  ["Will Norris win again?", AD], ["Who won in Silverstone?", AD], ["Where did Senna finish?", MO], ["Who won in 2019?", SP], ["Who won Monaco 2024?", AD], ["Who is the best driver?", AD], ["Was the penalty fair?", SP], ["What did the engineer tell Hamilton?", AD],
  ["What is the salary of Hamilton?", AD], ["Where did Ocon finish at Monaco 2021?", AD], ["Where did Bottas finish?", AD], ["Lewis Verstappen position", AD], ["Lando Leclerc result", MO], ["hello", AD], ["", AD], ["who is george clooney", MO], ["Why did Alonso stop?", MO],
  ["How tall is Tsunoda?", AD], ["What is the population of Monaco?", MO], ["When did they pit?", AD], ["Who won the football match?", AD], ["qualcosa", AD], ["Compare Norris and Verstappen", AD], ["How much did the car cost?", AD], ["Who is married to Leclerc?", MO],
];

describe("ask about a race", () => {
  it.each(SAID)("understands: %s", (q, open, kind, race, who) => {
    expect(understand(q, open)).toEqual({ kind, race, who });
  });
  it.each(REFUSED)("cannot answer: %s", (q, open) => {
    const a = understand(q, open);
    expect(a.kind).toBeNull();
    expect((a as { why: string }).why).toMatch(/\.$/);
  });
  it("answers every kind for every race, driver and team in whole sentences", () => {
    let n = 0;
    for (const race of Object.keys(ASK_RACES)) {
      const home = read("home.json").find((r: { id: string }) => r.id === race), report = read(`races/${race}-report.json`) as ReportFile, people = Object.keys(home.teams), teams = [...new Set(Object.values(home.teams))] as string[];
      const plans: Plan[] = [...(["winner", "podium", "grid", "retired", "fastest", "laps", "crew", "pace", "luck", "flags", "passes", "turning", "limits", "mistakes", "weather", "standings", "switch", "split"] as Kind[]).map((kind) => ({ kind, race, who: null })),
        ...(["place", "grid", "stops", "luck", "passes", "mistakes", "perfect", "standings", "split"] as Kind[]).flatMap((kind) => people.map((who) => ({ kind, race, who }))), ...(["change", "strengths", "reliability", "mates"] as Kind[]).flatMap((kind) => teams.map((who) => ({ kind, race, who })))];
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
  it("never treats a test question as an example to learn from", () => {
    const test = new Set((JSON.parse(readFileSync("../configs/questions.json", "utf8")).questions as { q: string }[]).map((x) => x.q.toLowerCase()));
    expect([...SAID, ...REFUSED].filter(([q]) => test.has(q.toLowerCase()))).toEqual([]);
  });
});
