import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { changeSay, changeWarn, fitSay, fitWarn, growthSay, growthWarn, leaning, orderAfter, orderBy, partsSay, reliabilitySay, setupSay, type Development, type Fit, type Reliability, type Setup, type Upgrades } from "./season";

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
  it("show every race at which a change could have started, not one alone", () => {
    const u = read<Upgrades>("2025-monaco", "upgrades"), c = u.teams["Kick Sauber"].change!, name = (i: number) => u.days[i].name;
    expect(c.first).toBeLessThan(c.at);
    expect(c.last).toBeGreaterThan(c.at);
    expect(changeSay(u, "Kick Sauber")).toContain(`anywhere from ${name(c.first)} to ${name(c.last)}`);
    expect(changeSay(u, "Kick Sauber")).toContain(`Without Monaco, ${name(u.teams["Kick Sauber"].without!.change!.at)} is the clearest.`);
  });
  it("warn about Monaco 2025 wherever its race pace is used, and nowhere else", () => {
    for (const race of ["2025-abu-dhabi", "2025-monaco"]) for (const w of [fitWarn(read<Fit>(race, "fit")), changeWarn(read<Upgrades>(race, "upgrades")), growthWarn(read<Development>(race, "development"))]) { expect(w).toMatch(/slowly on purpose/); expect(w).toMatch(/\.$/); expect(w).not.toMatch(ODD); }
    expect([fitWarn(read<Fit>("2024-sao-paulo", "fit")), changeWarn(read<Upgrades>("2024-sao-paulo", "upgrades")), growthWarn(read<Development>("2024-sao-paulo", "development"))]).toEqual([undefined, undefined, undefined]);
  });
  it("always call the set-up a guess, and make none in the rain", () => {
    for (const race of RACES) { const s = read<Setup>(race, "setup"); for (const t of Object.keys(s.teams)) expect(setupSay(s, t)).toMatch(/^Only a guess, because just the speed on the straights could be confirmed, not a set-up\. /); }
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
