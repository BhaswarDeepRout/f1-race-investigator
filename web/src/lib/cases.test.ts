import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { chances, investigate, next, state, type Brain, type Reading } from "./agent";
import { consistencySay, count, factsSay, limitsSay, mistakeSay, mistakesSay, OFFENCE, offence, outcome, pastSay, readingSay, slowSay, stewardSay, steps, verdict } from "./cases";
import type { Circuit, HomeRace, Limits, Mistakes, RaceFile, Slow, Stewards } from "./data";
import { personOf } from "./grid";
import { featureLink, parse } from "./links";

const read = <T,>(p: string) => JSON.parse(readFileSync(p, "utf8")) as T, web = <T,>(p: string) => read<T>(`public/data/${p}`);
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], home = web<HomeRace[]>("home.json"), brain = web<Brain>("slow-agent.json");
/** Nothing half-filled, no blame, and no word about anyone being wrong. */
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she|unfair|biased|dishonest|to blame|at fault|should have)\b/); expect(s).toMatch(/[.?]$/); };

describe.each(ids)("incident pages of %s", (id) => {
  const cases = web<Stewards>(`races/${id}-stewards.json`), limits = web<Limits>(`races/${id}-limits.json`), slow = web<Slow>(`races/${id}-slow.json`), found = web<Mistakes>(`races/${id}-mistakes.json`);
  const race = home.find((r) => r.id === id)!, circuit = web<Circuit>(`circuits/${id}.json`), file = web<RaceFile>(`races/${id}.json`), last = (c: string) => personOf(race.year, c).last;

  it("steward agent: nothing gives the outcome away before the visitor has decided", () => {
    for (const c of cases.cases) {
      const s = stewardSay(c, cases, last, false);
      whole(s);
      expect(s).not.toMatch(/reprimand|fine\b|warning|drive-through|-second|no further|%/);
      whole(stewardSay(c, cases, last, true));
      expect(stewardSay(c, cases, last, true)).toContain(outcome(c));
    }
  });
  it("steward agent: only the record of the offence moves the answer, and telemetry is a fact", () => {
    for (const c of cases.cases) {
      const s = steps(c, cases);
      s.forEach((x) => whole(x.text));
      expect(s.map((x) => x.chance).filter((x) => x !== null)).toEqual([cases.average, c.chance]);
      expect(s.length).toBe(c.facts ? 4 : 3);
      if (c.facts) { whole(factsSay(c.facts)); expect(s[3].text).toContain("not a reason"); }
      expect(c.offence in OFFENCE).toBe(true);
      expect(verdict(c.chance, cases.unsure)).toBe(c.chance > 0.4 && c.chance < 0.6 ? "not enough evidence" : c.chance >= 0.6 ? "penalty" : "no penalty");
    }
  });
  it("consistency: the cases in the sentence are the ones in the list, and too few cases are not judged", () => {
    for (const c of cases.cases) {
      const s = consistencySay(c, last);
      whole(s);
      if (c.older < 6) expect(s).toContain("too few");
      else expect(s).toContain(` ${c.similar.filter((q) => q.penalty === c.penalty).length} ended the same way`);
      for (const q of c.similar) { expect(pastSay(q)).toContain(String(q.year)); expect(offence(c.offence).length).toBeGreaterThan(5); }
    }
  });
  it("track limits: every turn is on this circuit, and the sessions add up to the weekend", () => {
    const sessions = [...new Set(limits.laps.map((l) => l.session))], sum = (m: Map<string, number>) => [...m.values()].reduce((a, b) => a + b, 0);
    whole(limitsSay(limits, null, last));
    for (const s of sessions) whole(limitsSay(limits, s, last));
    expect(sessions.reduce((a, s) => a + sum(count(limits, s)), 0)).toBe(limits.laps.length);
    for (const l of limits.laps) { expect(l.turn === null || circuit.corners.some((c) => c.name === l.turn)).toBe(true); expect(last(l.code)).toBeTruthy(); }
  });
  it("mistakes: every sentence says possible, and names a corner of this circuit", () => {
    whole(mistakesSay(found));
    for (const m of found.laps) {
      whole(mistakeSay(m, last));
      expect(mistakeSay(m, last)).toContain("possible");
      expect(circuit.corners.find((c) => c.name === m.corner)!.at).toBeCloseTo(m.at, 2);
      expect(m.now.length).toBe(m.usual.length);
      expect(m.lost).toBeGreaterThan(m.next);
    }
  });
  it("slow laps: lap times agree with the replay, and every reading becomes a full sentence", () => {
    const at = Object.values(slow.checks).map((_, k, all) => slow.opening + all.slice(0, k).reduce((a, b) => a + b, 0));
    for (const l of slow.laps) {
      const times = file.drivers.find((d) => d.code === l.code)!.laps.time;
      expect(times[l.lap - 1]).toBeGreaterThan(Math.min(...times.filter((t): t is number => !!t)));
      Object.keys(slow.checks).forEach((n, k) => whole(readingSay(n, l.x.slice(at[k], at[k] + slow.checks[n]), !!l.can[k])));
      const r = investigate(brain, l);
      const say = slowSay(l, last, r.order.length, [slow.causes[r.cause], r.chances[r.cause]], true);
      whole(say);
      if (r.chances[r.cause] < 0.5) expect(say).toMatch(/leans towards|not enough evidence/);
    }
  });
});

describe("the agent in the browser", () => {
  const cases = read<(Reading & { opened: number[]; cause: number; chance: number })[]>("../results/slow_browser_cases.json");
  it("opens the same checks and gives the same answer as Python on 200 cases", () => {
    expect(cases.length).toBe(200);
    for (const c of cases) {
      const r = investigate(brain, c);
      expect([...r.order].sort((a, b) => a - b)).toEqual(c.opened);
      expect(r.cause).toBe(c.cause);
      expect(r.chances[r.cause]).toBeCloseTo(c.chance, 3);
    }
  });
  it("never opens a check twice, and sees nothing of a closed one", () => {
    const c = cases[0], all = new Set(Object.keys(brain.checks).map((_, k) => k));
    expect(next(brain, c, all)).toBeNull();
    const blank = { ...c, x: c.x.map((v, i) => (i < brain.opening ? v : 9)) };
    expect([...state(brain, c, new Set())]).toEqual([...state(brain, blank, new Set())]);
    expect(chances(brain, c, new Set([1, 2])).reduce((a, b) => a + b, 0)).toBeCloseTo(1, 9);
  });
});

it("every incident page has its own link and comes back from it", () => {
  for (const p of ["stewards", "consistency", "slow", "mistakes", "limits"]) {
    expect(parse(featureLink(p, "2025-monaco"))).toMatchObject({ page: "feature", group: "incidents", feature: p, race: "2025-monaco" });
  }
});
