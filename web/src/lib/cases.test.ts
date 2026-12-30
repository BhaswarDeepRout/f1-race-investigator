import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { answer, chances, investigate, next, UNSURE, type Brain, type Reading } from "./agent";
import { consistencySay, count, differences, factsSay, limitsSay, mistakeSay, mistakesSay, OFFENCE, offence, outcome, pastSay, readingSay, slowSay, stewardSay, steps, unclear, verdict, whoSay } from "./cases";
import type { Circuit, HomeRace, Limits, Mistakes, RaceFile, Slow, Stewards } from "./data";
import { personOf } from "./grid";
import { featureLink, parse } from "./links";

const read = <T,>(p: string) => JSON.parse(readFileSync(p, "utf8")) as T, web = <T,>(p: string) => read<T>(`public/data/${p}`);
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], home = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => web<HomeRace>(`home/${id}.json`)), brain = web<Brain>("slow-reader.json");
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
      if (id === "2025-monaco" && c.cars.some((x) => x.code === "LEC") && c.outcome === "grid") expect(stewardSay(c, cases, last, true)).toContain("a grid penalty for Stroll");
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
      else expect(s).toContain(` ${c.similar.filter((q) => q.penalty === c.penalty).length || "none"} ended the same way`);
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
      expect(mistakeSay(m, last)).not.toMatch(/-\d|−\d/);
      expect(mistakeSay(m, last).includes("yellow flag")).toBe(m.yellow);
    }
  });
  it("slow laps: lap times agree with the replay, and every reading becomes a full sentence", () => {
    const at = Object.values(slow.checks).map((_, k, all) => slow.opening + all.slice(0, k).reduce((a, b) => a + b, 0));
    for (const l of slow.laps) {
      const times = file.drivers.find((d) => d.code === l.code)!.laps.time;
      expect(times[l.lap - 1]).toBeGreaterThan(Math.min(...times.filter((t): t is number => !!t)));
      Object.keys(slow.checks).forEach((n, k) => whole(readingSay(n, l.x.slice(at[k], at[k] + slow.checks[n]), !!l.can[k])));
      const looks = slow.causes[investigate(brain, l).answer], say = slowSay(l, last, looks, true);
      whole(say);
      if (l.facts.length) { expect(say).toContain("The timing data shows why"); expect(say).not.toContain("artificial"); }
      else expect(say).toContain(looks === UNSURE ? "does not look clearly like any" : "It looks most like our artificial");
      expect(say).not.toMatch(/the cause is|names|caused by/);
      for (const d of differences(l)) whole(`${d}.`);
    }
  });
  it("slow laps: whatever is opened, no cause that the timing data rules out is ever said, and none below the limit", () => {
    let seed = 7;
    const coin = () => (seed = (seed * 16807) % 2147483647) % 2 === 0;
    for (const l of slow.laps) {
      for (const f of ["pit stop", "flags", "weather", "traffic"]) expect(l.out).toContain(slow.causes.indexOf(f));
      const all = [...l.can.keys()], sets = [[], all, brain.start, ...all.map((k) => [k]), ...Array.from({ length: 6 }, () => all.filter(coin))];
      for (const open of sets) {
        const p = chances(brain, l, new Set(open)), a = answer(brain, p);
        for (const k of l.out) expect(p[k]).toBe(0);
        expect(l.out).not.toContain(a);
        if (slow.causes[a] !== UNSURE) expect(p[a]).toBeGreaterThanOrEqual(brain.limit);
      }
    }
  });
  it("slow laps: the counts on file are what this page gives", () => {
    const saved = read<{ app_races: Record<string, Record<string, number>> }>("../results/slow_page_check.json").app_races[id];
    const rest = slow.laps.filter((l) => !l.facts.length), said = rest.filter((l) => slow.causes[investigate(brain, l).answer] !== UNSURE).length;
    expect([slow.laps.length, slow.laps.length - rest.length, said, rest.length - said]).toEqual([saved.slow_laps, saved.facts, saved.says_something, saved.only_differences]);
  });
  it("penalties: the car is named when the source shows it, and otherwise the page says that it is not clear", () => {
    for (const c of cases.cases) for (const q of [c, ...c.similar]) {
      if (!q.penalty || q.cars.length < 2) { expect(whoSay(q)).toBe(""); continue; }
      if (q.who!.length) { expect(q.cars.map((x) => x.n)).toEqual(expect.arrayContaining(q.who!.map((x) => x.n))); expect(whoSay(q)).toMatch(/^for /); }
      else expect(unclear(q)).toBe(true);
    }
    for (const c of cases.cases) if (unclear(c)) expect(stewardSay(c, cases, last, true) + consistencySay(c, last)).toContain("does not make clear");
  });
});

describe("the reader in the browser", () => {
  const cases = read<(Reading & { answer: number; chance: number; asked: number })[]>("../results/slow_browser_cases.json");
  it("asks as many questions and gives the same answer as Python on 200 cases", () => {
    expect(cases.length).toBe(200);
    for (const c of cases) {
      const r = investigate(brain, c);
      expect([r.answer, r.order.length]).toEqual([c.answer, c.asked]);
      expect(Math.max(...r.chances)).toBeCloseTo(c.chance, 3);
    }
  });
  it("never opens a check twice, and sees nothing of a closed one", () => {
    const start = new Set(brain.start);
    for (const c of cases) {
      const r = investigate(brain, c);
      expect(new Set([...r.order, ...brain.start]).size).toBe(r.order.length + brain.start.length);
      const sizes = Object.values(brain.checks), at = sizes.map((_, k) => brain.opening + sizes.slice(0, k).reduce((a, b) => a + b, 0));
      const other = { ...c, x: c.x.map((v, i) => (i < brain.opening || brain.start.some((k) => i >= at[k] && i < at[k] + sizes[k]) ? v : 9)) };
      expect(chances(brain, other, start)).toEqual(chances(brain, c, start));
      expect(next(brain, other, start)).toBe(next(brain, c, start));
    }
  });
});

it("every incident page has its own link and comes back from it", () => {
  for (const p of ["stewards", "consistency", "slow", "mistakes", "limits"]) {
    expect(parse(featureLink(p, "2025-monaco"))).toMatchObject({ page: "feature", group: "incidents", feature: p, race: "2025-monaco" });
  }
});
