import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { changeSay, fitSay, growthSay, leaning, orderAfter, orderBy, partsSay, reliabilitySay, setupSay, type Development, type Fit, type Reliability, type Setup, type Upgrades } from "./season";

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
    for (const race of RACES) for (const [n, t] of Object.entries(read<Upgrades>(race, "upgrades").teams)) expect(/pace changed after/.test(changeSay(read<Upgrades>(race, "upgrades"), n))).toBe(t.chance! <= 0.04);
  });
  it("always call the set-up a guess, and make none in the rain", () => {
    for (const race of RACES) { const s = read<Setup>(race, "setup"); for (const t of Object.keys(s.teams)) expect(setupSay(s, t)).toMatch(/^A guess: /); }
    expect(setupSay(read<Setup>("2024-sao-paulo", "setup"), "Ferrari")).toMatch(/no guess/);
    expect([leaning(0.6), leaning(-0.6), leaning(0.1)]).toEqual(["straight-line speed", "grip in corners", "neither side"]);
  });
  it("say 'reason unknown' where no source names a cause", () => {
    const r = read<Reliability>("2025-monaco", "reliability"), out = r.cars.filter((c) => c.end === "unknown");
    expect(out.length).toBeGreaterThan(0);
    for (const c of out) expect(reliabilitySay(r, c.team, (x) => x)).toContain("reason unknown");
    for (const race of RACES) for (const n of Object.keys(read<Reliability>(race, "reliability").teams)) expect(reliabilitySay(read<Reliability>(race, "reliability"), n, (x) => x)).not.toMatch(/broke|engine|fault/i);
  });
  it("put the quickest team first", () => {
    const f = read<Fit>("2025-monaco", "fit"), d = read<Development>("2025-monaco", "development");
    expect(orderBy(f, "forecast")[0].forecast).toBe(Math.min(...f.teams.map((t) => t.forecast)));
    const o = orderAfter(d, 10);
    expect(d.teams[o[0]].form[10]).toBe(Math.min(...o.map((t) => d.teams[t].form[10]!)));
  });
  it("load no file of 2026 and small files only", () => {
    for (const x of readdirSync(DIR).filter((n) => /-(fit|before|upgrades|development|setup|reliability)\.json$/.test(n))) {
      const text = readFileSync(`${DIR}/${x}`, "utf8");
      expect(text).not.toMatch(/2026/);
      expect(text.length).toBeLessThan(40_000);
    }
  });
});
