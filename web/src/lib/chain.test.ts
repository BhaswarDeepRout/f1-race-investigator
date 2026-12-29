import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { duels, followingSay, overtakeSay, periodName, racecraftSay, safetySay, turningSay } from "./chain";
import type { Following, HomeRace, Overtake, Racecraft, RaceFile, Safety, Turning } from "./data";
import { personOf } from "./grid";
import { featureLink, parse } from "./links";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T, home = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => read<HomeRace>(`home/${id}.json`));
/** Nothing half-filled, no gendered word, and no word about blame or merit. */
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she|deserved?|fault|blame|unfair|undeserved|better driver|worse driver)\b/i); expect(s).not.toMatch(/ {2}/); expect(s).toMatch(/\.$/); };

describe.each(["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"])("batch 5 pages of %s", (id) => {
  const race = home.find((r) => r.id === id)!, last = (c: string) => personOf(race.year, c).last, file = read<RaceFile>(`races/${id}.json`);
  const craft = read<Racecraft>(`races/${id}-racecraft.json`), chance = read<Overtake>(`races/${id}-overtake.json`), following = read<Following>(`races/${id}-following.json`), safety = read<Safety>(`races/${id}-safety.json`), turning = read<Turning>(`races/${id}-turning.json`);
  const time = (c: string, lap: number) => file.drivers.find((d) => d.code === c)!.laps.time[lap - 1];

  it("racecraft: a full sentence for every driver, and every pass changes the order", () => {
    for (const c of Object.keys(craft.drivers)) { whole(racecraftSay(craft, c, last)); expect(craft.drivers[c].defending.held).toBeLessThanOrEqual(craft.drivers[c].defending.laps); }
    for (const p of craft.passes) {
      expect(p.gap).toBeGreaterThan(0);
      expect(p.after).toBeGreaterThan(0);
      if (p.at !== null) { expect(p.at).toBeGreaterThanOrEqual(0); expect(p.at).toBeLessThanOrEqual(1); }
      const a = time(p.by, p.lap), b = time(p.on, p.lap); // the lap times of the replay tell the same story
      if (a && b) expect(b - a).toBeCloseTo(p.gap + p.after, 1);
    }
  });
  it("overtake chance: a full sentence for every lap, and the duels hold every lap once", () => {
    for (const q of chance.laps) { whole(overtakeSay(q, last)); expect(q.gap).toBeLessThan(chance.close); expect(q.chance).toBeGreaterThanOrEqual(0); expect(q.chance).toBeLessThanOrEqual(1); }
    expect(duels(chance).flat().length).toBe(chance.laps.length);
    expect(chance.learned[1]).toBeLessThan(race.year);
  });
  it("following: a full sentence for every team, with or without enough laps", () => {
    for (const t of new Set(Object.values(race.teams))) whole(followingSay(following, t, id === "2025-monaco"));
    for (const t of Object.values(following.teams)) for (const v of [t.close, t.near]) if (v) expect(v.laps).toBeGreaterThanOrEqual(following.least.such);
    if (id === "2024-sao-paulo") expect(followingSay(following, "Ferrari")).toContain("nothing can be compared");
  });
  it("safety car luck: places add up, and a full sentence for every car and period", () => {
    if (!safety.periods.length) { const s = safetySay(safety, 0, null, last); whole(s); expect(s).toContain("no safety car period"); }
    safety.periods.forEach((p, i) => {
      whole(`${periodName(p)}.`);
      expect(p.cars.reduce((s, c) => s + c.places, 0)).toBe(0);
      for (const c of [...p.cars.map((x) => x.drv), "ALB"]) whole(safetySay(safety, i, c, last));
    });
  });
  it("turning points: a full sentence for every lap, chances share 100%, and no lap speaks of a later one", () => {
    for (let lap = 1; lap <= turning.total; lap++) {
      const s = turningSay(turning, lap, last);
      whole(s);
      expect(s).toContain("Only what was known on that lap is used");
      expect(s).not.toMatch(/\ba (8\d?%|11%|18%)/);
      for (const [, n] of s.matchAll(/\blap (\d+)/gi)) expect(Number(n)).toBeLessThanOrEqual(lap);
      expect(Object.values(turning.chance).reduce((x, v) => x + (v[lap - 1] ?? 0), 0)).toBeCloseTo(1, 1);
    }
    for (const list of [turning.order, turning.gaps, turning.lap_times]) expect(list.length).toBe(turning.total);
    expect(turning.states.length).toBe(turning.total);
  });
  it("links lead to each page", () => {
    for (const f of ["racecraft", "overtake", "following", "safety", "turning"] as const) expect(parse(featureLink(f, id))).toMatchObject({ page: "feature", feature: f, race: id });
  });
});
