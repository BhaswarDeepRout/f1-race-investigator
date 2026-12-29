import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Alike, HomeRace, Perfect, Pressure, PressureKind, Prints, Progress, RaceFile, Traces } from "./data";
import { alikeSay, gain, guesses, perfectSay, pressureSay, printSay, progressSay } from "./drivers";
import { lastOf, personOf } from "./grid";
import { featureLink, parse } from "./links";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T, home = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => read<HomeRace>(`home/${id}.json`));
/** Nothing half-filled, no gendered word, and no word about a person's character or about a driving style. */
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she|nerves|cracks?|choke|mentally|weak|talent|better driver|driving style)\b/i); expect(s).toMatch(/\.$/); };

describe.each(["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"])("driver pages of %s", (id) => {
  const race = home.find((r) => r.id === id)!, last = (c: string) => personOf(race.year, c).last, file = read<RaceFile>(`races/${id}.json`), traces = read<Traces>(`races/${id}-traces.json`);
  const prints = read<Prints>(`races/${id}-fingerprint.json`), alike = read<Alike>(`races/${id}-similar.json`), perfect = read<Perfect>(`races/${id}-perfect.json`), progress = read<Progress>(`races/${id}-progress.json`), pressure = read<Pressure>(`races/${id}-pressure.json`);

  it("fingerprint: every driver and corner has a full sentence, and a newcomer gets no name", () => {
    for (const code of Object.keys(prints.traces)) prints.corners.forEach((_, k) => {
      const s = printSay(prints, code, k, null, last);
      whole(s);
      if (prints.new.includes(code)) expect(s).toContain("has no answer");
    });
    for (const a of Object.values(prints.answers)) { const g = guesses(a); expect(g[0][1]).toBeGreaterThanOrEqual(g[g.length - 1][1]); expect(g.reduce((x, y) => x + y[1], 0)).toBeLessThan(1.01); }
  });
  it("similar laps: every lap that is offered or matched has a speed trace to draw", () => {
    const has = new Set(Object.entries(traces.laps).flatMap(([c, v]) => v.map((t) => `${c} ${t.lap}`)));
    for (const [c, laps] of Object.entries(alike.laps)) for (const [n, q] of Object.entries(laps)) {
      expect(has.has(`${c} ${n}`)).toBe(true);
      for (const [d, m] of q.near) { expect(has.has(`${d} ${m}`)).toBe(true); expect(race.teams[d]).not.toBe(race.teams[c]); }
      whole(alikeSay(alike, c, Number(n), last));
    }
  });
  it("perfect lap: agrees with the lap times and sector times of the replay files", () => {
    for (const session of ["Qualifying", "Race"] as const) for (const b of perfect.sessions[session]) {
      whole(perfectSay(b, session, last));
      whole(perfectSay(b, session, last, perfect.sessions[session]));
      if (gain(b) >= 0.0005) expect(perfectSay(b, session, last)).toContain("best case");
      if (session !== "Race") continue;
      const times = file.drivers.find((d) => d.code === b.code)!.laps.time;
      expect(times[b.real_lap - 1]).toBeCloseTo(b.real, 3);
      expect(Math.min(...times.filter((t): t is number => !!t))).toBeCloseTo(b.real, 3);
      for (const t of traces.laps[b.code] ?? []) if (t.splits) expect(t.splits[0]).toBeGreaterThanOrEqual(b.sectors[0] - 0.0015);
    }
  });
  it("progress: nothing after this season, and no change of a driver is claimed", () => {
    for (const c of Object.keys(progress.drivers)) {
      const s = progressSay(progress, c, race.year, (x) => lastOf(race.year, x)), q = progress.drivers[c];
      whole(s);
      expect(s).not.toMatch(/\b[A-Z]{3}\b/);
      expect(s).not.toMatch(/became|improved|got (better|worse)/);
      expect(s.includes("This does not show progress")).toBe(q.seasons.some((x) => x.year < race.year));
      for (const x of q.seasons) { expect(x.year).toBeLessThanOrEqual(race.year); expect(x.races).toBeGreaterThanOrEqual(progress.least); expect(x.low).toBeLessThanOrEqual(x.gap); expect(x.high).toBeGreaterThanOrEqual(x.gap); }
      for (const x of q.here) expect(race.teams[x.mate]).toBe(race.teams[c]);
    }
  });
  it("pressure: full sentences for every driver and kind, and the chasing cars are in the race", () => {
    for (const [c, d] of Object.entries(pressure.drivers)) {
      for (const k of ["behind", "last", "rain"] as PressureKind[]) {
        const s = pressureSay(pressure, c, k, race.year, last, id === "2025-monaco");
        whole(s);
        expect(s).toMatch(/^No difference between drivers could be shown\./);
        expect(s.includes("on purpose")).toBe(id === "2025-monaco" && k !== "rain");
      }
      for (const [lap, who, gap, share] of d.close) { expect(who in race.teams).toBe(true); expect(gap).toBeLessThan(pressure.close); expect(share).toBeLessThan(0.02); expect(lap).toBeLessThanOrEqual(file.total_laps); }
    }
  });
});

it("every driver page of batch 4 has its own link and comes back from it", () => {
  for (const p of ["fingerprint", "similar", "perfect", "progress", "pressure"]) expect(parse(featureLink(p, "2025-monaco"))).toMatchObject({ page: "feature", group: "drivers", feature: p, race: "2025-monaco" });
});
