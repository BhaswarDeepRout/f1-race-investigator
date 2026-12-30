import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { afterTheTest, ALL, count, ENTRIES, fan, featuresOf, GROUPS, oneDriver, turn } from "./groups";
import { nothingFor, RACES } from "./races";

const saved = JSON.parse(readFileSync("../results/features.json", "utf8")) as { n: number; state: string; passed_its_check: boolean | null; before_2026?: string; in_2026?: string }[];

describe("how well it works", () => {
  it("counts what the results file says, and leaves nobody out", () => {
    const of = (f: (x: (typeof saved)[number]) => boolean) => saved.filter(f).length;
    expect(ALL).toHaveLength(35);
    expect(count("passed")).toBe(of((x) => x.passed_its_check === true));
    expect(count("failed")).toBe(of((x) => x.passed_its_check === false));
    expect(count("artificial")).toBe(of((x) => x.state.includes("artificial")));
    expect(count("passed") + count("failed") + count("few") + count("artificial")).toBe(35);
    const had = saved.filter((x) => x.before_2026 === "passed");
    expect(afterTheTest()).toEqual({ had: had.length, held: had.filter((x) => x.in_2026 === "passed").length, failed: had.filter((x) => x.in_2026 === "failed").length, few: had.filter((x) => x.in_2026?.startsWith("too few")).length,
      others: of((x) => x.passed_its_check === true && x.before_2026 === undefined) + 1, lost: ["perfect"] });
    expect([count("passed"), count("failed"), count("few"), count("artificial")]).toEqual([10, 21, 3, 1]);
    expect(ENTRIES.perfect.state).toBe("missed its limit in one race of 2026");
  });
  it("gives all 35 about the same space, with whole sentences and no gap in them", () => {
    for (const id of ALL) {
      const f = ENTRIES[id];
      for (const [s, most] of [[f.brief, 135], [f.limit, 95]] as const) {
        expect(s, id).toMatch(/^[A-Z0-9].*\.$/);
        expect(s, id).not.toMatch(/[{}]|undefined|nan/);
        expect(s.length, `${id}: ${s}`).toBeLessThanOrEqual(most);
        expect(s.length, `${id}: ${s}`).toBeGreaterThan(25);
      }
      if (f.tests?.locked === "failed") expect(f.tests.line, id).toMatch(/^On 2026/);
    }
  });
});

describe("the four group pages", () => {
  it("open with something to show in every race, each feature of a group in turn, and each list has every feature once", () => {
    for (const g of GROUPS) {
      const openers = RACES.map(([r]) => turn(g, r)[0]);
      expect(new Set(openers).size, g).toBeGreaterThanOrEqual(Math.min(RACES.length, featuresOf(g).length) - 2);
      for (const [r] of RACES) {
        expect([...turn(g, r)].sort()).toEqual([...featuresOf(g)].sort());
        for (const id of turn(g, r).slice(0, 5)) if (g !== "incidents") expect(nothingFor(id, r), `${g} ${r} ${id}`).toBe(false);
      }
    }
    expect(GROUPS.flatMap(featuresOf)).toHaveLength(35);
  });
  it("ask a question as a fan would, about the chosen driver, team and race", () => {
    for (const id of ALL) {
      expect(fan(id, { driver: "Norris", team: "McLaren", place: "Monaco 2025" })).toMatch(/^[A-Z][^{}]*\?$/);
      expect(fan(id, {})).not.toMatch(/[{}]/);
    }
    expect(new Set(ALL.map((id) => ENTRIES[id].fan)).size).toBe(35);
  });
  it("is about one driver: the chosen one, else the one that the opening feature shows", () => {
    expect(oneDriver("STR", null)).toBe("STR");
    expect(oneDriver("STR", { now: [], able: [] })).toBe("STR");
    expect(oneDriver("STR", { now: ["ALB"], able: ["ALB", "SAI"] })).toBe("ALB");
    expect(oneDriver("BEA", { now: ["COL", "BEA"], able: ["COL", "BEA"] })).toBe("BEA");
    // Lawson stopped on lap 1, so the questions are about the other car of the incident.
    expect(oneDriver("ALB", { now: ["LAW", "BEA"], able: ["LAW", "BEA"] }, { ALB: "Williams", BEA: "Haas F1 Team" })).toBe("BEA");
  });
  it("every feature suggests two others, and is suggested by at least one", () => {
    const said = ALL.flatMap((id) => { const r = ENTRIES[id].related; expect(new Set([id, ...r]).size).toBe(3); return r; });
    expect(new Set(said).size).toBe(35);
    for (const id of ALL) expect(said.filter((x) => x === id).length, id).toBeLessThanOrEqual(3);
  });
});
