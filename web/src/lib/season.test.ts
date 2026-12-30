import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { changeSay, changeWarn, fitSay, fitWarn, growthSay, growthWarn, fastest, orderAfter, orderBy, partsSay, reliabilitySay, setupSay, speedOf, type Development, type Fit, type Reliability, type Setup, type Upgrades } from "./season";

const RACES = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], DIR = "public/data/races";
const read = <T>(race: string, name: string): T => JSON.parse(readFileSync(`${DIR}/${race}-${name}.json`, "utf8"));
const ODD = /undefined|NaN|null|Infinity|\bhe\b|\bshe\b|\bhis\b|\bher\b/;

describe("the five pages of batch 6", () => {
  it.each(RACES)("say a whole sentence for every team at %s", (race) => {
    const f = read<Fit>(race, "fit"), u = read<Upgrades>(race, "upgrades"), d = read<Development>(race, "development"), s = read<Setup>(race, "setup"), r = read<Reliability>(race, "reliability");
    const all = [...f.teams.map((t) => fitSay(f, t.team)), ...Object.keys(u.teams).flatMap((t) => [changeSay(u, t), ...u.days.map((_, i) => partsSay(u, t, i))]), ...Object.keys(d.teams).map((t) => growthSay(d, t)),
      ...Object.keys(d.teams).map((t) => setupSay(s, t)), ...Object.keys(r.teams).map((t) => reliabilitySay(r, t, (c) => c))];
    expect(all.length).toBeGreaterThan(200);
    for (const x of all) { expect(x).not.toMatch(ODD); expect(x).toMatch(/\.$/); }
  });
  it.each(RACES)("never say that a part gave a team its pace at %s", (race) => {
    const u = read<Upgrades>(race, "upgrades");
    for (const t of Object.keys(u.teams)) expect(changeSay(u, t)).not.toMatch(/upgrade|part|because|thanks|gave|caused/i);
  });
  it("name a change only when random orders seldom show one", () => {
    for (const race of RACES) for (const [n, t] of Object.entries(read<Upgrades>(race, "upgrades").teams)) expect(/pace changed during/.test(changeSay(read<Upgrades>(race, "upgrades"), n))).toBe(t.chance! <= 0.04);
  });
  it("name no race after which a pace changed", () => {
    for (const race of RACES) { const u = read<Upgrades>(race, "upgrades"); for (const t of Object.keys(u.teams)) for (const d of u.days) expect(changeSay(u, t)).not.toContain(d.name); }
    expect(changeSay(read<Upgrades>("2025-monaco", "upgrades"), "Kick Sauber")).toContain("After which race it changed cannot be told.");
  });
  it("warn about Monaco 2025 wherever its race pace is used, and nowhere else", () => {
    for (const race of ["2025-abu-dhabi", "2025-monaco"]) for (const w of [fitWarn(read<Fit>(race, "fit")), changeWarn(read<Upgrades>(race, "upgrades")), growthWarn(read<Development>(race, "development"))]) { expect(w).toMatch(/slowly on purpose/); expect(w).toMatch(/\.$/); expect(w).not.toMatch(ODD); }
    expect([fitWarn(read<Fit>("2024-sao-paulo", "fit")), changeWarn(read<Upgrades>("2024-sao-paulo", "upgrades")), growthWarn(read<Development>("2024-sao-paulo", "development"))]).toEqual([undefined, undefined, undefined]);
  });
  it("compare two speeds, name no set-up, and compare nothing in the rain", () => {
    for (const race of RACES) {
      const s = read<Setup>(race, "setup");
      for (const t of Object.keys(s.teams)) { expect(setupSay(s, t)).toMatch(/They do not show which set-up the team had chosen\.$/); expect(setupSay(s, t)).not.toMatch(/lean/); }
      for (const w of ["straight", "corner"] as const) { const v = fastest(s, w).map((t) => speedOf(s.teams[t], w)); expect(v).toEqual([...v].sort((a, b) => b - a)); }
    }
    expect(setupSay(read<Setup>("2024-sao-paulo", "setup"), "Ferrari")).toMatch(/nothing to compare/);
  });
  it("give the reason that F1DB names, or say that it is unknown", () => {
    const r = read<Reliability>("2025-monaco", "reliability"), out = r.cars.filter((c) => c.why);
    expect(out.map((c) => c.end).sort()).toEqual(["crash", "mechanical"]);
    for (const c of out) expect(reliabilitySay(r, c.team, (x) => x)).toContain(`(${c.why})`);
    const silent = { ...r, cars: r.cars.map((c) => (c === out[0] ? { ...c, why: undefined, end: "unknown" as const } : c)) };
    expect(reliabilitySay(silent, out[0].team, (x) => x)).toContain("(reason unknown)");
  });
  it("give every car the same chance to fail", () => {
    for (const race of RACES) { const r = read<Reliability>(race, "reliability"); expect(new Set(Object.keys(r.teams).map((n) => reliabilitySay(r, n, (x) => x).split("So every car")[1])).size).toBe(1); }
  });
  it("put the quickest team first", () => {
    const f = read<Fit>("2025-monaco", "fit"), d = read<Development>("2025-monaco", "development");
    expect(orderBy(f, "forecast")[0].forecast).toBe(Math.min(...f.teams.map((t) => t.forecast)));
    const o = orderAfter(d, 10);
    expect(d.teams[o[0]].form[10]).toBe(Math.min(...o.map((t) => d.teams[t].form[10]!)));
  });
  it("load small files only, and no page of an older race knows 2026", () => {
    for (const x of readdirSync(DIR).filter((n) => /-(fit|before|upgrades|development|setup|reliability)\.json$/.test(n))) {
      const text = readFileSync(`${DIR}/${x}`, "utf8");
      if (!x.startsWith("2026")) expect(text).not.toMatch(/2026/);
      expect(text.length).toBeLessThan(40_000);
    }
  });
});
