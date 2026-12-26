import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Forecast, Pits, RaceFile, Tyres } from "./data";
import { personOf } from "./grid";
import { allowed, compare, finishers, historyOf, legal, needs, nextMoment, opening, raced, refused, view } from "./plans";
import { forecastSay, pitsSay, strategistSay, tyresSay, whatIfSay } from "./say";
import { drive, finish, placeAt, quantile, realPlan, type Stop, type StrategyFile } from "./strategy";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/races/${p}`, "utf8")) as T;
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she)\b/); expect(s).toMatch(/[.)]$/); };

/** Change everything in the file that happened after a lap, and everything that was judged from the whole race. */
function changeFuture(f: StrategyFile, lap: number): StrategyFile {
  const g = structuredClone(f);
  g.states = g.states.slice(0, lap) + "r".repeat(g.total - lap);
  g.quick = g.quick.map((q, i) => (i >= lap ? 999 : q));
  g.known = g.known.map((k, i) => (i >= lap ? { pace: { VER: 1 }, kinds: { S: [50, 50] }, near: [9, 9], stop: [99, 99], lap: 77, slow: 55 } : k));
  g.whole = { pace: { VER: 1 }, kinds: { S: [50, 50] }, near: [9, 9], stop: [99, 99], lap: g.whole.lap.map(() => 88), slow: g.whole.slow.map(() => 66), miss: 9 };
  g.spread = [500];
  for (const c of Object.values(g.cars)) {
    c.end = c.end.map((t, i) => (i >= lap ? t * 3 + 1000 : t));
    c.tyre = [...c.tyre].map((k, i) => (i >= lap ? "S" : k)).join("");
    c.age = c.age.map((a, i) => (i >= lap ? 99 : a));
    c.fresh = [...c.fresh.filter((n) => n <= lap), lap + 2];
    c.visits = [...c.visits.filter((v) => v.lap <= lap), { lap: lap + 1, kind: "stop", seconds: 1, at: 1, why: "", extra: 9, over: 9 }];
  }
  return g;
}

describe.each(ids)("strategy of %s", (id) => {
  const f = read<StrategyFile>(`${id}-strategy.json`), file = read<RaceFile>(`${id}.json`), last = (c: string) => personOf(f.year, c).last;

  it("shows the strategist nothing that happens after the lap", () => {
    const from = opening(f), kinds = f.dry ? (["S", "M", "H"] as const) : (["I", "W"] as const);
    for (const code of finishers(f)) for (const lap of [from, from + 1, 17, 26, 33, 41, f.total - 4]) {
      if (lap < from) continue;
      // With and without stops of the visitor, and with one planned for the next lap.
      for (const stops of [[], [{ lap: from + 2, kind: kinds[1], age: 1 }], [{ lap: 20, kind: kinds[0], age: 1 }, { lap: lap + 1, kind: kinds[1], age: 1 }]] as Stop[][]) {
        const a = view(f, code, stops.filter((s) => s.lap > from), lap);
        expect(view(changeFuture(f, lap), code, stops.filter((s) => s.lap > from), lap)).toEqual(a);
        expect(allowed(view(changeFuture(f, lap), code, stops, lap))).toEqual(allowed(view(f, code, stops, lap)));
      }
    }
  });

  it("agrees with the replay file on when every car ended every lap", () => {
    for (const [c, x] of Object.entries(f.cars)) {
      const d = file.drivers.find((q) => q.code === c)!, off = x.end.map((t, i) => t - d.laps.end[i]);
      expect(Math.max(...off) - Math.min(...off)).toBeLessThan(0.05);
      expect([...x.tyre].join()).toBe(d.laps.tyre.join());
    }
  });

  it("only offers legal plans, and every plan that was really driven to the flag is legal", () => {
    for (const code of finishers(f)) {
      const real = realPlan(f, code, 1);
      expect(refused(f, historyOf(f, code, 1), real, 1)).toBe(null);
      expect(legal(f, historyOf(f, code, f.total), [])).toBe(true);
    }
  });

  it("cannot end the game with a plan against the rules", () => {
    const from = opening(f);
    for (const code of finishers(f).slice(0, 6)) {
      // A visitor who always stays out as long as the page lets them.
      let stops: Stop[] = [], lap = from;
      while (lap < f.total) {
        const v = view(f, code, stops, lap);
        if (v.forced) { const k = allowed(v); expect(k.length).toBeGreaterThan(0); stops = [...stops, { lap: lap + 1, kind: k[0], age: 1 }]; lap++; } else lap = nextMoment(f, lap, v.need.sets ? Math.max(1, Math.min(5, v.left - 2 * v.need.sets - 1)) : 5);
      }
      expect(legal(f, historyOf(f, code, from), stops)).toBe(true);
      expect(stops.every((s) => s.lap < f.total)).toBe(true);
    }
  });

  it("gives ranges in order, the same every time, and whole sentences", () => {
    for (const code of finishers(f).slice(0, 5)) {
      const from = Math.max(opening(f), 5), real = { ...realPlan(f, code, from) }, i = real.stops.findIndex((s) => !s.free), other = { ...real, stops: real.stops.map((s, k) => (k === i ? { ...s, lap: s.lap + 3 } : s)) };
      const a = compare(f, code, other, real, from, "whole", 60), b = compare(f, code, other, real, from, "whole", 60);
      expect(a).toEqual(b);
      for (const s of [a.mine, a.real]) { expect(s.low).toBeLessThanOrEqual(s.mid); expect(s.mid).toBeLessThanOrEqual(s.high); expect(s.low).toBeGreaterThan(0); }
      whole(whatIfSay(code, last, a, false)); whole(whatIfSay(code, last, a, true)); whole(strategistSay(last(code), a));
      expect(`${whatIfSay(code, last, a, false)} ${strategistSay(last(code), a)}`).not.toMatch(/wrong|mistake|foolish|should have|bad/i);
      const nothing = compare(f, code, real, real, from, "whole", 40);
      expect(nothing.mine).toEqual(nothing.real);
      // The picture and the sentence come from the same runs.
      expect(a.lead).toHaveLength(f.total - from);
      if (a.gain && f.cars[code].end.length === f.total) expect(Math.abs(a.lead[a.lead.length - 1] - a.gain.mid)).toBeLessThan(4);
      if (nothing.gain) expect(nothing.gain).toEqual({ low: 0, mid: 0, high: 0 });
    }
  });

  it("puts real cars in their real places", () => {
    const order = finishers(f).map((c) => finish(f, c, f.cars[c].end, 0).place);
    expect(new Set(order).size).toBe(order.length);
    const lead = finishers(f)[0];
    expect(placeAt(f, lead, f.total, f.cars[lead].end[f.total - 1])).toBe(1);
  });

  it("has whole sentences about tyres, forecasts and stops for every driver", () => {
    const t = read<Tyres>(`${id}-tyres.json`), p = read<Pits>(`${id}-pits.json`), c = read<Forecast>(`${id}-forecast.json`);
    whole(pitsSay(p, last));
    expect(pitsSay(p, last)).not.toMatch(/stationary|crew's stop/i);
    for (const code of Object.keys(t.stints)) {
      whole(tyresSay(t, code, last));
      expect(t.stints[code][0].first).toBe(1);
      t.stints[code].forEach((s, i) => { if (i) expect(s.first).toBe(t.stints[code][i - 1].last + 1); });
      for (const lap of [3, 12, 30, 50]) whole(forecastSay(c, code, lap, last));
    }
    if (!t.dry) { expect(tyresSay(t, "VER", last)).toMatch(/none is shown/); expect(c.made).toBeUndefined(); return; }
    for (const [code, made] of Object.entries(c.made!)) for (const [lap, m] of Object.entries(made)) {
      expect(m.change).toHaveLength(c.far);
      // The forecast starts from the driver's own last three clean laps on these tyres.
      const mine = Object.entries(c.times![code]).filter(([n]) => Number(n) <= Number(lap)).map(([, v]) => v).slice(-3);
      expect(Math.abs(m.last - (mine[0] + mine[1] + mine[2]) / 3)).toBeLessThan(0.002);
    }
    c.range!.forEach(([a, b]) => expect(a).toBeLessThan(b));
  });
});

describe("rules of a race", () => {
  const f = (id: string) => read<StrategyFile>(`${id}-strategy.json`), start = (kinds: string) => ({ kinds: [...kinds] as never[], sets: kinds.length });
  const stop = (lap: number, kind: string, free = false): Stop => ({ lap, kind: kind as Stop["kind"], free });
  it("a dry race needs two kinds", () => {
    expect(legal(f("2025-abu-dhabi"), start("M"), [stop(20, "M")])).toBe(false);
    expect(legal(f("2025-abu-dhabi"), start("M"), [stop(20, "H")])).toBe(true);
  });
  it("Monaco 2025 needs three sets", () => {
    expect(needs(f("2025-monaco"), start("M"), [stop(20, "H")])).toEqual({ sets: 1, kind: false });
    expect(legal(f("2025-monaco"), start("M"), [stop(20, "M"), stop(40, "M")])).toBe(false);
    expect(legal(f("2025-monaco"), start("M"), [stop(20, "M"), stop(40, "H")])).toBe(true);
  });
  it("tyres changed under a red flag count as a set, and cost no stop", () => {
    const g = f("2025-monaco");
    expect(legal(g, start("M"), [stop(20, "H", true), stop(40, "H")])).toBe(true);
    const c = g.cars.LEC.end[29], run = (free: boolean) => drive(g, "LEC", { start: "H", age: 8, stops: [stop(35, "H", free)] }, 30, c, 40).end.at(-1)!;
    expect(run(false) - run(true)).toBeGreaterThan(15);
  });
  it("in the rain nothing is required", () => expect(legal(f("2024-sao-paulo"), start("I"), [])).toBe(true));
  it("does not guess about tyres older than anyone drove", () => {
    const g = f("2025-abu-dhabi"), most = raced(g).find((k) => k.kind === "S")!.oldest;
    expect(refused(g, start("H"), { start: "H", age: 1, stops: [stop(10, "S")] }, 1)).toMatch(/Nobody drove/);
    expect(most).toBeLessThan(15);
  });
});

it("quantiles", () => { expect(quantile([3, 1, 2], 0.5)).toBe(2); expect(quantile([0, 10], 0.1)).toBeCloseTo(1); });
