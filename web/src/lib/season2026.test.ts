import { describe, expect, it } from "vitest";
import { helmet, patternOf } from "./art";
import { understand } from "./ask";
import { ENTRIES } from "./groups";
import { FACTS, NOT_A_TEST } from "./facts";
import grid from "./grid.json";
import { partName } from "./season";
import { awaySay, LEFT_OUT, LIST, matching, oddSay, untimedSay, type Race } from "./races";

type Season = { teams: Record<string, { code: string; main: string }>; drivers: Record<string, { name: string; last: string; number: number }> };
const now = (grid as unknown as Record<string, Season>)["2026"], old = (grid as unknown as Record<string, Season>)["2025"], races = LIST.filter((r) => r.year === 2026);
const made = (more: Partial<Race>): Race => ({ ...LIST[0], year: 2026, ...more });

describe("the season 2026", () => {
  it("has 11 teams, new drivers and the changed race numbers, and leaves 2025 as it was", () => {
    expect(Object.keys(now.teams)).toHaveLength(11);
    for (const t of ["Audi", "Cadillac"]) { expect(now.teams[t]).toBeDefined(); expect(old.teams[t]).toBeUndefined(); }
    expect([now.drivers.NOR.number, now.drivers.VER.number, now.drivers.LIN.number, now.drivers.HAD.number]).toEqual([1, 3, 41, 6]);
    expect([old.drivers.NOR.number, old.drivers.VER.number]).toEqual([4, 1]);
    expect(["LIN", "PER", "BOT"].map((c) => now.drivers[c].last)).toEqual(["Lindblad", "Pérez", "Bottas"]);
    expect(new Set(Object.values(now.teams).map((t) => t.main)).size).toBe(11);
    expect(new Set(Object.values(now.teams).map((t) => t.code)).size).toBe(11);
  });
  it("gives the two drivers of a team two helmets, and every helmet its number", () => {
    const pairs = [["HUL", "BOR", "Audi"], ["PER", "BOT", "Cadillac"], ["LAW", "LIN", "Racing Bulls"], ["VER", "HAD", "Red Bull Racing"]];
    for (const [a, b, team] of pairs) {
      const x = { year: 2026, code: a, team, second: false }, y = { year: 2026, code: b, team, second: true };
      expect(helmet(x, true, patternOf(x, y))).not.toBe(helmet(y, true, patternOf(y, x)));
      expect(helmet(x, true)).toContain(`>${now.drivers[a].number}<`);
    }
  });
  it("is found together with the older race of the same circuit", () => {
    for (const r of races) {
      const same = LIST.filter((x) => x.place === r.place), typed = matching(r.place, LIST).map((x) => x.id);
      for (const x of same) expect(typed, r.place).toContain(x.id);
      expect(matching(r.name, LIST).map((x) => x.id)).toEqual([r.id]);
      const p = understand(`Who won ${r.name}?`, LIST[0].id);
      expect(p.kind && p.race).toBe(r.id);
    }
    expect(races.filter((r) => LIST.some((x) => x.place === r.place && x.year === 2025)).length).toBeGreaterThan(5);
  });
  it("says what is missing and why, and only there", () => {
    for (const r of LIST) for (const page of ["fit", "development", "upgrades", "driver-or-car"]) expect(!!untimedSay(page, r.id)).toBe(r.year === 2026);
    expect(untimedSay("fit", races[0].id)).toContain("end with 2025");
    expect(untimedSay("replay", races[0].id)).toBeNull();
  });
  it("names the slow races of a season on the pages that count them", () => {
    const r = made({ round: 9, odd: [["Monaco", 6], ["Spain", 14]] });
    expect(oddSay("development", r)).toMatch(/^In Monaco and in Spain 2026, .*Both races count/);
    expect(oddSay("fit", r)).toMatch(/^In Monaco 2026, .*That race counts/);
    expect(oddSay("fit", made({ round: 4, odd: [["Monaco", 6]] }))).toBeUndefined();
    for (const x of LIST) expect(!!x.odd, x.id).toBe(x.year === 2026);
  });
  it("says where a race was run that left its circuit", () => {
    expect(awaySay(made({ event: "Bahrain Grand Prix", circuit: "Sepang", land: "Malaysia", own: true }))).toBe("The Bahrain Grand Prix of 2026 was run at Sepang in Malaysia, and this is that circuit. Our source has no corner numbers for it, so the corners have our own letters.");
    for (const r of LIST) expect(!!awaySay(r)).toBe(!!r.circuit);
  });
  it("names every race that was left out, with the reason", () => {
    for (const r of LEFT_OUT) { expect(LIST.some((x) => x.id === r.id)).toBe(false); expect(r.why.length).toBeGreaterThan(20); }
  });
  it("holds the other 18 features against facts, apart from the locked test", () => {
    expect(Object.keys(FACTS)).toHaveLength(18);
    for (const [id, f] of Object.entries(FACTS)) { expect(ENTRIES[id as keyof typeof ENTRIES].tests?.locked ?? "no verdict", id).toMatch(/^no verdict/); expect(f.said.length).toBeGreaterThan(40); expect(f.said).not.toMatch(/undefined|NaN|null/); }
    expect(NOT_A_TEST).toContain("not a second locked test");
  });
});

it("writes no word of a part twice", () => {
  expect(partName("Floor Floor Board")).toBe("Floor Board");
  expect(partName("Rear Corner")).toBe("Rear Corner");
});
