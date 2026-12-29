import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { ReportFile, Sentence } from "./ask";
import { everyone, lineUp } from "../ui/bits";
import type { HomeRace, Limits, Pace, Racecraft, Safety, Stewards, Turning } from "./data";
import features from "./features.json";
import { personOf, teamOf } from "./grid";
import names from "./last-names.json";
import { changeOfTyres, extraPoint, gaps, rulesOf, seasonSay, splitSay, splitWarn, switchSay, textOf, TYRE, type DriverCar, type Rain } from "./round";
import type { Reliability } from "./season";
import { hadFastest, hadSprints, racePoints, realRules, standings, TABLES, withTable, type Rules, type SeasonFile, type Table } from "./standings";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T, saved = (p: string) => JSON.parse(readFileSync(`../${p}`, "utf8"));
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], YEARS = [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025], last = (c: string) => (names as Record<string, string>)[c];
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she)\b/); expect(s).toMatch(/\.$/); };
const plain = (s: string) => s.normalize("NFKD").replace(/[^\w ]/g, "").toUpperCase();

describe.each(YEARS)("the season of %i", (year) => {
  const s = read<SeasonFile>(`seasons/${year}.json`), official = saved("configs/official_standings.json").seasons[year] as { drivers: [string, number][]; teams: [string, number][] };
  it("gives the FIA's final standings exactly", () => {
    const mine = standings(s, realRules(year), "drivers"), teams = standings(s, realRules(year), "teams");
    expect(official.drivers.length).toBeGreaterThan(18);
    for (const [name, points] of official.drivers) {
      const word = plain(name).split(" ").at(-1)!, found = mine.filter((r) => plain(s.drivers[r.id].name).split(" ").at(-1) === word);
      expect(found.map((r) => r.points), name).toContain(points);
    }
    expect(teams.map((r) => [r.id, r.points]).sort()).toEqual(official.teams.map(([t, p]) => [t, p]).sort());
  });
  it("notices one wrong point", () => {
    const winner = s.races[0].cars.find((c) => c[2] === 1)!, wrong: SeasonFile = { ...s, races: s.races.map((r, i) => (i ? r : { ...r, cars: r.cars.map((c) => (c === winner ? [c[0], c[1], 2] : c)) as typeof r.cars })) };
    expect(standings(wrong, realRules(year), "drivers").map((r) => r.points)).not.toEqual(standings(s, realRules(year), "drivers").map((r) => r.points));
  });
  it("knows the helmet, number and team colours of everyone it draws", () => {
    if (year < 2024) return;
    for (const d of Object.values(s.drivers)) expect(personOf(year, d.code)?.number, d.name).toBeGreaterThan(0);
    for (const r of s.races) for (const [, t] of r.cars) expect(teamOf(year, s.teams[t])?.main, s.teams[t]).toMatch(/^#/);
  });
  it("says whole sentences for every set of rules, and lists every rule", () => {
    for (const table of ["real", 2003, 1991, "wins"] as Table[]) for (const sprints of [true, false]) for (const fastest of [true, false]) {
      if ((sprints && !hadSprints(year)) || (fastest && !hadFastest(year))) continue;
      const rules: Rules = { table, sprints, fastest };
      whole(seasonSay(s, rules));
      for (const of of ["drivers", "teams"] as const) {
        const all = standings(s, rules, of);
        expect(all.map((r) => r.place)).toEqual([...all.map((r) => r.place)].sort((a, b) => a - b));
        if (table === "wins") expect(all[0].places[0]).toBe(Math.max(...all.map((r) => r.places[0])));
      }
    }
    rulesOf(s).forEach(whole);
    expect(rulesOf(s).join(" ")).toContain(hadFastest(year) ? "One point for the fastest lap" : "No point for the fastest lap");
  });
});
it("leaves sprints out with an older table, and says when they decide who is champion", () => {
  const s = read<SeasonFile>("seasons/2025.json"), old = withTable(realRules(2025), 1991, 2025), top = (r: Rules) => standings(s, r, "drivers").slice(0, 2).map((x) => [s.drivers[x.id].name, x.points, x.places[0]]);
  expect(old).toEqual({ table: 1991, sprints: false, fastest: false });
  expect(top(old)).toEqual([["Norris", 136, 7], ["Verstappen", 133, 8]]);
  expect(top({ ...old, sprints: true })).toEqual([["Verstappen", 165, 8], ["Norris", 165, 7]]);
  expect(seasonSay(s, old)).toContain("The sprints decide this: if they counted too, it would be Verstappen, level with Norris on 165 points but with more wins.");
  expect(seasonSay(s, { ...old, sprints: true })).toContain("The sprints decide this: without them, it would be Norris, with 136 points to Verstappen's 133.");
  expect(seasonSay(read<SeasonFile>("seasons/2024.json"), withTable(realRules(2024), 1991, 2024))).not.toContain("The sprints decide");
  expect(withTable({ ...old, sprints: true }, 2003, 2025)).toEqual({ table: 2003, sprints: true, fastest: false });
  expect(withTable(old, "real", 2024)).toEqual(realRules(2024));
});
it("knows the special races: half points in Belgium 2021, a smaller table never needed since, and no point for a fastest lap outside the first ten", () => {
  const s = read<SeasonFile>("seasons/2021.json"), spa = s.races.findIndex((r) => r.event === "belgian-grand-prix");
  expect(racePoints(s.races[spa], 2021, "real")[0]).toBe(12.5);
  expect(TABLES.real.reduce((a, b) => a + b, 0)).toBe(101);
  expect(extraPoint(s, spa)).toBeNull();
});

describe.each(ids)("driver or car, %s", (id) => {
  const d = read<DriverCar>(`races/${id}-drivercar.json`);
  it("gives a range to every part, and says when the two cannot be separated", () => {
    for (const x of d.drivers) {
      const say = splitSay(d, x.code, last);
      whole(say);
      expect(x.driver === null).toBe(x.races < d.least);
      if (!x.driver || !x.car) { expect(say).toContain("are needed"); continue; }
      for (const p of [x.driver, x.car]) { expect(p[1]).toBeLessThanOrEqual(p[0]); expect(p[2]).toBeGreaterThanOrEqual(p[0]); }
      expect(say.includes("cannot be told apart")).toBe(!x.apart);
      expect(x.apart).toBe(x.driver[1] * x.driver[2] > 0);
      expect(say.match(/range|anything from/g)!.length).toBeGreaterThanOrEqual(2);
    }
    // Two teammates have the same car part.
    for (const a of d.drivers) for (const b of d.drivers) if (a.team === b.team && a.car && b.car) expect(a.car).toEqual(b.car);
    expect(d.links.pairs).toBeGreaterThan(20);
  });
  it("warns about Monaco 2025 wherever its pace is used", () => {
    const w = splitWarn(d);
    expect(!!w).toBe(id !== "2024-sao-paulo");
    if (w) { whole(w); expect(w).toContain("Monaco 2025"); }
  });
});

describe("rain switch point", () => {
  const d = read<Rain>("rain.json"), all = [...d.races, ...Object.values(d.app)].flatMap((r) => r.changes);
  it("compares two tyres only with enough laps, and names no best lap", () => {
    expect(all.length).toBeGreaterThan(20);
    for (const c of all) {
      whole(changeOfTyres(c));
      expect(changeOfTyres(c)).toContain(`Most cars were on ${TYRE[c.new]} tyres from lap ${c.at}.`);
      expect(!!c.lines).toBe(c.laps.ok);
      if (!c.laps.ok) { expect(changeOfTyres(c)).toContain("too few to compare"); continue; }
      expect(c.laps.old).toBeGreaterThanOrEqual(d.least[0]); expect(c.laps.new).toBeGreaterThanOrEqual(d.least[0]);
      expect(Math.min(c.laps.old_cars, c.laps.new_cars)).toBeGreaterThanOrEqual(d.least[1]); expect(c.laps.both).toBeGreaterThanOrEqual(d.least[2]);
      expect(gaps(c).length).toBe(c.laps.both);
    }
  });
  it("keeps to the kinds of tyre in the race for the three races of the app", () => {
    for (const id of ids) { whole(switchSay(d.app[id])); expect(d.app[id].changes).toEqual([]); }
    expect(switchSay(d.app["2025-monaco"])).toContain("slick tyres from start to finish");
  });
  it("holds no race of 2026", () => expect(Math.max(...d.races.map((r) => r.year))).toBe(2025));
});

/** Reads the place that a value names, by the same rules as the Python check. */
describe.each(ids)("race report, %s", (id) => {
  const r = read<ReportFile>(`races/${id}-report.json`), all = r.sentences, say = all.map(textOf), of = (p: string) => all.filter((s) => s.page === p);
  const state = (p: string) => (features as Record<string, { state: string }>)[p].state;
  it("has whole sentences, and as many values as gaps", () => {
    for (const s of all) { whole(textOf(s)); expect(s.pattern.split("{}").length - 1).toBe(s.facts.length); expect(s.pattern.replace("F1DB", "")).not.toMatch(/\d/); }
    expect(new Set(say).size).toBe(say.length);
  });
  it("agrees with the pages it quotes", () => {
    const has = (p: string, ...what: (string | number)[]) => { const t = of(p).map(textOf).join(" "); for (const w of what) expect(t).toContain(String(w)); };
    const pace = read<Pace & { drivers: Record<string, { pace: number }> }>(`races/${id}-pace.json`), race = read<Racecraft>(`races/${id}-racecraft.json`), turn = read<Turning>(`races/${id}-turning.json`), limits = read<Limits>(`races/${id}-limits.json`);
    expect(pace).toBeTruthy();
    const most = Math.max(...Object.values(race.drivers).map((x) => x.made));
    has("racecraft", most, ...Object.keys(race.drivers).filter((c) => race.drivers[c].made === most).map(last));
    const marked = new Set(turn.turns.map(([l, c]) => `${l}${c}`)), big = turn.points.filter((x) => marked.has(`${x.lap}${x.code}`)).sort((a, b) => Math.abs(b.after - b.before) - Math.abs(a.after - a.before))[0];
    has("turning", `lap ${big.lap}`, last(big.code), `${Math.round(100 * big.before)}%`, `${Math.round(100 * big.after)}%`);
    has("limits", limits.laps.filter((l) => l.session === "Race").length);
    const safety = read<Safety>(`races/${id}-safety.json`);
    expect(of("safety").length > 0).toBe(safety.periods.length > 0);
    const stop = read<Reliability>(`races/${id}-reliability.json`), out = r.cars.filter((c) => c.end === "DNF").map((c) => c.code);
    for (const c of out) expect(stop.cars.find((x) => x.drv === c)!.end).not.toBe("finished");
    expect(read<Stewards>(`races/${id}-stewards.json`)).toBeTruthy();
  });
  it("names a failed page only together with its state on the page, and says it in words where a result of a model is quoted", () => {
    // All but the turning points quote plain counts: overtakes, places, deleted laps, decisions. The page shows the state of the quoted page beside each sentence.
    for (const s of all) if (s.page && state(s.page) !== "passed") expect(["turning", "reliability", "stewards", "racecraft", "safety", "limits"]).toContain(s.page);
    expect(state("turning")).not.toBe("passed");
    expect(of("turning").map(textOf).join(" ")).toContain("its chances are too low");
  });
  it("gives a driver the same helmet as the season page", () => {
    const year = Number(id.slice(0, 4)), s = read<SeasonFile>(`seasons/${year}.json`), homes = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => read<HomeRace>(`home/${id}.json`)), teams: Record<string, string> = {};
    for (const x of s.races) for (const [d, t] of x.cars) teams[s.drivers[d].code] = s.teams[t];
    const here = lineUp(year, homes.find((x) => x.id === id)!.teams), there = everyone(year, teams, homes);
    for (const [c, who] of here) if (there.get(c)!.team === who.team) expect(there.get(c)!.second, c).toBe(who.second);
  });
  it("agrees with the season's results", () => {
    const [year, ...rest] = id.split("-"), s = read<SeasonFile>(`seasons/${year}.json`), it2 = s.races.find((x) => x.event === `${rest.join("-")}-grand-prix`)!, place = (n: number) => s.drivers[it2.cars.find((c) => c[2] === n)![0]].code;
    expect(r.record.podium.map((p) => p.code)).toEqual([1, 2, 3].map(place));
    expect(r.record.laps).toBe(it2.laps);
  });
  it("shows only places on the track", () => { for (const s of all as Sentence[]) for (const [c, at] of s.spots) { expect(r.cars.map((x) => x.code)).toContain(c); expect(at).toBeGreaterThanOrEqual(0); expect(at).toBeLessThanOrEqual(1); } });
});
it("loads no file of 2026 outside the replay", () => {
  expect(readdirSync("public/data/seasons").sort()).toEqual(YEARS.map((y) => `${y}.json`));
  expect(readdirSync("public/data/races").filter((f) => f.startsWith("2026"))).toEqual([]);
});

it("puts a lead beside what a win gives, because a point is not worth the same in every table", () => {
  const s = read<SeasonFile>("seasons/2025.json"), with1991 = seasonSay(s, withTable(realRules(2025), 1991, 2025)), wins = seasonSay(s, withTable(realRules(2025), "wins", 2025));
  expect(with1991).toContain("The lead is 3 points, where a win gives 10. With the real rules it was 2 points, where a win gives 25.");
  expect(wins).not.toContain("The lead is");
  expect(seasonSay(s, realRules(2025))).not.toContain("The lead is");
});
