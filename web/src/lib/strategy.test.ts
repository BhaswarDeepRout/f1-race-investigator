import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { Forecast, Pits, RaceFile, Tyres } from "./data";
import { personOf } from "./grid";
import { allowed, compare, doubt, finishers, historyOf, legal, needs, nextMoment, opening, openingPlan, played, raced, refused, view, whatIf, WIDE, type Compared } from "./plans";
import { forecastSay, pitsSay, strategistSay, tyresSay, whatIfSay } from "./say";
import simulated from "./simulated.json";
import { drive, finish, placeAt, quantile, realPlan, type Stop, type StrategyFile } from "./strategy";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/races/${p}`, "utf8")) as T;
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she)\b/); expect(s).toMatch(/[.)]$/); };

/** Change everything in the file that happened after a lap, and everything that was judged from the whole race. */
function changeFuture(f: StrategyFile, lap: number): StrategyFile {
  const g = structuredClone(f);
  g.states = g.states.slice(0, lap) + "r".repeat(g.total - lap);
  g.quick = g.quick.map((q, i) => (i >= lap ? 999 : q));
  g.known = g.known.map((k, i) => (i >= lap ? { pace: { VER: 1 }, kinds: { S: [50, 50] }, stop: [99, 99], lap: 77, slow: 55 } : k));
  g.whole = { pace: { VER: 1 }, kinds: { S: [50, 50] }, stop: [99, 99], lap: g.whole.lap.map(() => 88), slow: g.whole.slow.map(() => 66), miss: 9 };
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

/** Three cars on a clear track of 60 laps. A leads and laps in `slow` seconds, C follows B, and B is the one that is driven again. */
function made(slow: number, more: Partial<StrategyFile> = {}): StrategyFile {
  const car = (first: number, lap: number) => ({ team: "T", end: Array.from({ length: 60 }, (_, i) => first + lap * (i + 1)), tyre: "H".repeat(60), age: Array(60).fill(1), fresh: [], visits: [] });
  return { id: "made", year: 2025, event: "Made", total: 60, dry: true, mixed: false, rules: null, states: "g".repeat(60), quick: Array(60).fill(null), passing: [-7.5, 10], spread: [0], known: Array(60).fill(null),
    whole: { pace: { A: slow, B: 90, C: 90 }, kinds: { H: [0, 0] }, stop: [2, 20], lap: Array(60).fill(0), slow: Array(60).fill(0), miss: 0 }, cars: { A: car(0, slow), B: car(0.8, 90), C: car(1.2, 90) }, ...more };
}
describe("what held the simulation back before 27 December 2026", () => {
  const go = (f: StrategyFile, stops: Stop[] = [], from = 10, upto = 20) => drive(f, "B", { start: "H", age: 1, stops }, from, f.cars.B.end[from - 1], upto).end;
  it("passing is judged on the clear lap, as it was learned: following a car costs nothing more", () => {
    // A second faster is enough to get by here, half a second is not. The gap is 0.8 s, which used to cost half a second a lap.
    const f = made(91);
    f.cars.A.end = f.cars.A.end.map((_, i) => f.cars.B.end[9] - 0.8 + 91 * (i - 9));
    expect(go(f)[0] - f.cars.B.end[9]).toBeCloseTo(90, 5);
    f.passing = [-12.5, 10];
    expect(go(f)[0]).toBeGreaterThan(f.cars.A.end[10]);
  });
  it("a car that is held up does not drop behind the car that follows it", () => {
    const f = made(90.5, { passing: [-99, 0] });
    f.cars.A.end = f.cars.A.end.map((_, i) => f.cars.B.end[9] - 0.4 + 90.5 * (i - 9));
    f.cars.C.end = f.cars.A.end.map((t) => t + 0.6);
    go(f).forEach((t, i) => { expect(t).toBeGreaterThan(f.cars.A.end[10 + i]); expect(t).toBeLessThan(f.cars.C.end[10 + i]); });
  });
  it("nobody loses or gains a place behind the safety car", () => {
    const f = made(120, { states: "g".repeat(10) + "s".repeat(5) + "g".repeat(45), quick: Array(60).fill(124) });
    for (const [c, late] of [["A", -1], ["C", 0.3]] as const) f.cars[c].end = f.cars[c].end.map((_, i) => f.cars.B.end[9] + late + 120 * (i - 9));
    go(f, [], 10, 15).forEach((t, i) => { expect(t).toBeGreaterThan(f.cars.A.end[10 + i]); expect(t).toBeLessThan(f.cars.C.end[10 + i]); });
  });
  it("a slow stop costs its time once, on the lap that holds the pit box", () => {
    const stop = (from: number) => go(made(200, { whole: { ...made(200).whole, stop: [17, 3] } }), [{ lap: 12, kind: "H", extra: 10 }], from, 14), plain = 90;
    expect(stop(10).map((t, i, a) => Math.round(t - (a[i - 1] ?? made(200).cars.B.end[9]) - plain))).toEqual([0, 27, 3, 0]);
    // Started on the lap of the stop, the ten seconds have already been lost.
    expect(Math.round(stop(12)[0] - made(200).cars.B.end[11] - plain)).toBe(3);
  });
});

describe("cars that cannot be simulated", () => {
  const f = read<StrategyFile>("2024-sao-paulo-strategy.json"), name = (c: string) => personOf(2024, c).last;
  const some = (real: [number, number], mine: [number, number], truth: number): Compared => ({ real: { low: real[0], mid: real[0], high: real[1] }, mine: { low: mine[0], mid: mine[0], high: mine[1] }, truth, gain: null, lead: [] });
  it("are those whose real result is outside the range, or whose range is too wide", () => {
    expect(doubt(some([3, 5], [2, 4], 4))).toBe(null);
    expect(doubt(some([3, 5], [2, 4], 2))).toBe("outside");
    expect(doubt(some([3, 5], [2, 4], 6))).toBe("outside");
    expect(doubt(some([3, 3 + WIDE], [2, 4], 4))).toBe(null);
    expect(doubt(some([3, 4 + WIDE], [2, 4], 4))).toBe("wide");
    expect(doubt(some([3, 5], [2, 3 + WIDE], 4))).toBe("wide");
  });
  it("Verstappen at São Paulo: shown now that the real win is in range, and refused as soon as it is not", () => {
    const now = whatIf(f, "VER", openingPlan(f, "VER"));
    expect(now.truth).toBe(1);
    expect(now.real.low).toBe(1);
    expect(doubt(now)).toBe(null);
    // One second a lap slower the simulation no longer gives the win, as on the first version of the page.
    const slower = structuredClone(f);
    slower.whole.pace.VER += 1;
    const then = whatIf(slower, "VER", openingPlan(slower, "VER")), text = whatIfSay("VER", name, then, false);
    expect(doubt(then)).toBe("outside");
    expect(text).toMatch(/^Verstappen cannot be simulated in this race\. For the plan that Verstappen really drove, the simulation gives .*, but in the race Verstappen was 1st on the road\. So no place is shown for a changed plan\.$/);
    expect(strategistSay("Verstappen", then)).toBe(text);
    whole(text);
  });
  it("a refused car gets no place for its changed plan in either page", () => {
    for (const id of ids) {
      const g = read<StrategyFile>(`${id}-strategy.json`), who = (c: string) => personOf(g.year, c).last;
      for (const code of simulated.what_if[id as "2025-monaco"].outside) expect(whatIfSay(code, who, whatIf(g, code, openingPlan(g, code)), false)).not.toMatch(/With this plan|would finish/);
    }
  });
});
/** The figures beside the page come from the check. They must be what a visitor really gets, car by car. */
describe.each(ids)("what the pages of %s show", (id) => {
  const f = read<StrategyFile>(`${id}-strategy.json`), at = id as "2025-monaco";
  it.each([["what_if", (c: string) => whatIf(f, c, openingPlan(f, c))], ["game", (c: string) => played(f, c, realPlan(f, c, opening(f)).stops)]] as const)("%s", (kind, run) => {
    const said = simulated[kind][at], rows = finishers(f).map((c) => [c, run(c)] as const), of = (why: string) => rows.filter(([, r]) => doubt(r) === why).map(([c]) => c).sort();
    expect(rows).toHaveLength(said.cars);
    expect(of("outside")).toEqual(said.outside);
    expect(of("wide")).toEqual(said.too_wide);
    expect(rows.reduce((s, [, r]) => s + Math.abs(r.real.mid - r.truth), 0) / rows.length).toBeCloseTo(said.place_miss, 0);
  }, 30_000);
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
