import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Cars, Circuit, Ghosts, HomeRace, Mates, Pace, RaceFile, Traces } from "./data";
import features from "./features.json";
import long from "./features-long.json";
import { lapOf, leadAt, lostBy, placeAt } from "./ghost";
import { personOf, teamOf } from "./grid";
import { BEHIND, Replay } from "./replay";
import { featureLink, parse } from "./links";
import { carsSay, disagree, ghostSay, KINDS, lapAndPaceSay, level, matesSay, paceSay, rankBy, replaySay } from "./say";
import { read as valueAt } from "./surface";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T;
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], home = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => read<HomeRace>(`home/${id}.json`));
const SOURCE = process.env.F1_TRACE_SOURCE ?? join(homedir(), "f1data", "shared", "trace-source");
/** Nothing half-filled may reach a reader. */
const whole = (s: string) => { expect(s).not.toMatch(/undefined|NaN|null|Infinity|\{|\}|\b(his|her|he|she)\b/); expect(s).toMatch(/\.$/); };

describe.each(ids)("features of %s", (id) => {
  const mates = read<Mates>(`races/${id}-mates.json`), cars = read<Cars>(`races/${id}-cars.json`), pace = read<Pace>(`races/${id}-pace.json`), { now, then: ghosts } = read<Required<Ghosts> & { then: NonNullable<Ghosts["then"]> }>(`ghosts/${id}.json`);
  const traces = read<Traces>(`races/${id}-traces.json`), circuit = read<Circuit>(`circuits/${id}.json`), file = read<RaceFile>(`races/${id}.json`), race = home.find((r) => r.id === id)!;
  const last = (c: string) => personOf(race.year, c).last;

  it("teammates: corners cover the whole lap, and add up to about the lap gap", () => {
    expect(mates.edges[0]).toBe(0);
    expect(mates.edges.at(-1)).toBe(1);
    for (const t of mates.teams) {
      whole(matesSay(t, last));
      expect(t.drivers.every((d) => race.teams[d] === t.team)).toBe(true);
      expect(t.gap === undefined).toBe(t.laps < 5);
      if (t.gap === undefined) continue;
      expect(t.corners!.map((c) => c.name)).toEqual(circuit.corners.map((c) => c.name));
      expect(t.faster![0] + t.faster![1]).toBeLessThanOrEqual(t.laps);
      expect(t.low!).toBeLessThanOrEqual(t.gap);
      expect(t.high!).toBeGreaterThanOrEqual(t.gap);
    }
  });

  it("teammates: the lap gap is the middle one of the lap times in the replay file", () => {
    // Two files made by different scripts must agree. The shared laps are not listed, so the gap must be one that these two drivers really had, or lie halfway between two.
    for (const t of mates.teams.filter((x) => x.gap !== undefined)) {
      const [a, b] = t.drivers.map((c) => file.drivers.find((d) => d.code === c)!.laps.time), all = a.flatMap((x, i) => (x && b[i] ? [b[i]! - x] : [])).sort((x, y) => x - y);
      const near = all.reduce((m, v, i) => Math.min(m, Math.abs(v - t.gap!), ...all.slice(i + 1).map((w) => Math.abs((v + w) / 2 - t.gap!))), 9);
      expect(near).toBeLessThan(0.0006);
    }
  });

  it("car strengths: the parts cover the lap, every team is there, and the average is zero", () => {
    let at = 0;
    for (const s of cars.sections) { expect(s.start).toBeCloseTo(at, 3); expect(s.end).toBeGreaterThan(s.start); at = s.end; }
    expect(at).toBe(1);
    expect(new Set(Object.keys(cars.teams))).toEqual(new Set(Object.values(race.teams)));
    const shown = Object.values(cars.teams).filter((t) => t.seconds);
    for (const t of Object.values(cars.teams)) expect(!!t.seconds).toBe(t.laps >= cars.least);
    KINDS.forEach((_, k) => expect(Math.abs(shown.reduce((s, t) => s + t.seconds![k], 0))).toBeLessThan(0.002 * shown.length));
    for (const [name, t] of Object.entries(cars.teams)) { whole(carsSay(name, cars)); expect(t.laps).toBeLessThanOrEqual(t.clean); }
  });

  it("race pace: every step adds up, and drivers with too few laps are named", () => {
    for (const d of pace.drivers) {
      expect(d.raw - d.tyre - d.lap - d.traffic).toBeCloseTo(d.pace, 3);
      expect(d.laps).toBeGreaterThanOrEqual(pace.least);
      expect(d.low).toBeLessThan(d.high);
      const times = file.drivers.find((x) => x.code === d.code)!.laps.time.filter((x): x is number => x !== null);
      expect(d.raw).toBeGreaterThan(Math.min(...times));
      expect(d.raw).toBeLessThan(Math.max(...times));
    }
    expect(new Set([...pace.drivers.map((d) => d.code), ...Object.keys(pace.too_few)])).toEqual(new Set(file.drivers.map((d) => d.code)));
    expect(Object.values(pace.too_few).every((n) => n < pace.least)).toBe(true);
    expect(rankBy(pace, (d) => d.pace).get(pace.drivers[0].code)).toBe(1);
    expect(level(pace)[0].code).toBe(pace.drivers[0].code);
    whole(paceSay(pace, last));
    for (const a of file.drivers) for (const b of file.drivers) if (a !== b) whole(lapAndPaceSay(a.code, b.code, 0.1, pace, last));
  });

  it("ghost lap: exact at the end, at every official sector time, and never backwards", () => {
    // The small file of this page holds the same best laps as the replay's file.
    for (const [c, l] of Object.entries(traces.laps)) expect(now.laps[c]).toEqual(l.length ? expect.objectContaining(l.at(-1)!) : undefined);
    for (const [c, l] of Object.entries(now.laps)) expect(l.quicker?.time ?? null).toBe((traces.left_out[c] ?? []).filter((x) => x.time < l.time).sort((x, y) => x.time - y.time)[0]?.time ?? null);
    const all = [...Object.entries(now.laps).map(([c, t]) => ({ c, t, s: now.sectors })), ...Object.entries(ghosts.laps).map(([c, t]) => ({ c, t, s: ghosts.sectors }))];
    const you = all[0], a = lapOf(you.t, you.s);
    for (const { t, s } of all) {
      const b = lapOf(t, s), lost = lostBy(a, b);
      expect(lost.at(-1)).toBeCloseTo(t.time - you.t.time, 2);
      if (t.splits) s.forEach((x, i) => expect(Math.abs(valueAt(b.when, x) - t.splits![i])).toBeLessThan(0.03));
      expect(placeAt(b, 0)).toBe(0);
      expect(placeAt(b, t.time + 1)).toBe(1);
      for (let k = 1, before = 0; k < 40; k++) { const p = placeAt(b, (k / 40) * t.time); expect(p).toBeGreaterThan(before); before = p; }
      expect(leadAt(a, b, 1e4)).toBeCloseTo(t.time - you.t.time, 2);
      whole(ghostSay("Norris", "Leclerc of 2024", lost));
    }
  });

  it("ghosts are from the other season at the same circuit, and everyone has a helmet and a team", () => {
    expect(ghosts.year).not.toBe(race.year);
    expect(ghosts.event).toBe(race.event);
    expect(Math.abs(ghosts.sectors[0] - traces.sectors[0]) + Math.abs(ghosts.sectors[1] - traces.sectors[1])).toBeLessThan(0.005);
    for (const [c, l] of Object.entries(ghosts.laps)) { expect(personOf(ghosts.year, c).number).toBeGreaterThan(0); expect(teamOf(ghosts.year, l.team).code).toMatch(/^[A-Z0-9]{2,3}$/); }
  });

  it("laps left out are never offered, and come with their time", () => {
    for (const [c, list] of Object.entries(traces.left_out)) for (const l of list) {
      expect(traces.laps[c].some((t) => t.lap === l.lap)).toBe(false);
      expect(l.time).toBeGreaterThan(50);
    }
  });

  it("replay: the sentence is whole at any moment, and does not change when the future does", () => {
    const replay = new Replay(file);
    for (const share of [0, 0.004, 0.1, 0.33, 0.5, 0.8, 1]) for (const code of replay.codes) {
      const clock = share * replay.end, text = replaySay(replay.at(clock), code, last, file.total_laps);
      whole(text);
      const later = structuredClone(file);
      for (const d of later.drivers) d.laps.time = d.laps.time.map((v, i) => (d.laps.end[i] > clock ? 1 : v));
      later.status = later.status.filter((s) => s.at <= clock);
      expect(replaySay(new Replay(later).at(clock), code, last, file.total_laps)).toBe(text);
    }
    expect(replaySay(replay.at(BEHIND + 1), replay.codes[0], last, file.total_laps)).toMatch(/^Lap 1 of/);
  });
});

describe.skipIf(!existsSync(join(SOURCE, "2024-monaco.json"))).each([["2024-sao-paulo", "2025-sao-paulo"], ["2025-abu-dhabi", "2024-abu-dhabi"], ["2025-monaco", "2024-monaco"]])("saved ghosts for %s", (id, from) => {
  it("are within 0.1 km/h of the source at every point", () => {
    const g = read<Ghosts>(`ghosts/${id}.json`).then!, source = JSON.parse(readFileSync(join(SOURCE, `${from}.json`), "utf8")) as Record<string, { speed: number[] }>;
    expect(g.id).toBe(from);
    for (const [c, t] of Object.entries(g.laps)) {
      const { speed } = lapOf(t, g.sectors), want = source[`${c} ${t.lap}`].speed;
      expect(Math.max(...want.map((v, i) => Math.abs(v - speed[i])))).toBeLessThanOrEqual(0.1);
    }
  });
});

describe("teammates whose two measures disagree", () => {
  const row = (id: string, a: string, b: string) => read<Mates>(`races/${id}-mates.json`).teams.find((t) => t.drivers[0] === a && t.drivers[1] === b)!;
  const say = (id: string, a: string, b: string) => matesSay(row(id, a, b), (c) => personOf(2025, c).last);
  it("Norris is 0.87 s faster than Piastri at Abu Dhabi, but level in true race pace", () => {
    expect(disagree(row("2025-abu-dhabi", "NOR", "PIA"))).toBe(true);
    expect(say("2025-abu-dhabi", "NOR", "PIA")).toMatch(/^Two measures disagree\. Over 22 laps [^.]*, Norris was 0\.87 s a lap faster than Piastri\. But in true race pace, with tyres, fuel and traffic taken out, they were level\./);
  });
  it("Sainz is 3.13 s faster than Albon at Monaco over 6 laps, but Albon is 0.2 s faster in true race pace", () => {
    expect(disagree(row("2025-monaco", "ALB", "SAI"))).toBe(true);
    expect(say("2025-monaco", "ALB", "SAI")).toMatch(/^Two measures disagree\. Over 6 laps [^.]*, Sainz was 3\.13 s a lap faster than Albon\. But in true race pace, [^.]*, Albon was 0\.20 s a lap faster, which is within the normal spread\./);
  });
  it("does not cry wolf when both say the same", () => {
    expect(disagree(row("2025-abu-dhabi", "HAM", "LEC"))).toBe(false);
    expect(say("2025-abu-dhabi", "HAM", "LEC")).toMatch(/^Leclerc was 1\.60 s a lap faster than Hamilton, .* In true race pace Leclerc was 0\.57 s a lap faster as well\./);
  });
});

describe("sentences", () => {
  const name = (c: string) => ({ A: "Ames", B: "Bell" })[c]!;
  const row = { team: "T", drivers: ["A", "B"] as [string, string], laps: 20, gap: 0.3, low: 0.2, high: 0.4, older: 0, corners: [{ name: "1", gap: 0.2, a: 90, b: 88 }, { name: "2", gap: -0.05, a: 90, b: 95 }] };
  it("name the faster teammate, and say so when it is not clear", () => {
    expect(matesSay(row, name)).toBe("Ames was 0.30 s a lap faster than Bell, over 20 laps that both drove clean on the same kind of tyre. On the shared laps, most of it came around turn 1 (0.20 s). Bell was quicker around turn 2, by 0.05 s.");
    expect(matesSay({ ...row, low: -0.1 }, name)).toMatch(/^No clear difference\./);
    expect(matesSay({ team: "T", drivers: ["A", "B"], laps: 1 }, name)).toMatch(/share only 1 lap /);
  });
  it("put one lap beside the whole race, and say so when they differ", () => {
    const one = (code: string, pace: number) => ({ code, laps: 40, raw: pace, tyre: 0, lap: 0, traffic: 0, pace, low: pace, high: pace });
    const p = { drivers: [one("A", 90), one("B", 90.3)], too_few: {}, least: 10, used: 1, clean: 1, near: [1, 2] as [number, number], traffic: [0, 0] as [number, number], wear: {} };
    expect(lapAndPaceSay("A", "B", 0.4, p, name)).toBe("These are single laps. Over the whole race, Ames was 0.30 s a lap faster in true race pace as well.");
    expect(lapAndPaceSay("B", "A", 0.4, p, name)).toBe("These are single laps, and the whole race says otherwise: in true race pace Ames was 0.30 s a lap faster.");
    expect(lapAndPaceSay("A", "B", 0.4, { ...p, drivers: [one("A", 90), one("B", 90.02)] }, name)).toMatch(/level in true race pace\.$/);
    expect(lapAndPaceSay("A", "B", 0.4, { ...p, drivers: [one("A", 90)] }, name)).toMatch(/no true race pace for Bell: 10 clean laps/);
  });
  it("say who finishes ahead of the ghost, and who led on the way", () => {
    expect(ghostSay("Ames", "Bell", [0, -0.2, 0.1])).toBe("Ames finishes 0.100 s ahead. Bell was ahead by up to 0.20 s, 50% of the way round.");
    expect(ghostSay("Ames", "Bell", [0, 0, -0.1])).toBe("Bell finishes 0.100 s ahead. Bell was never clearly behind.");
  });
});

describe("links", () => {
  it("open the right feature and keep the race", () => {
    for (const id of ["teammates", "pace", "ghost", "strengths"]) expect(parse(featureLink(id, "2025-monaco", { d: "NOR" }))).toMatchObject({ page: "feature", feature: id, race: "2025-monaco" });
    expect(parse("#/drivers")).toEqual({ page: "group", group: "drivers", race: null });
    expect(parse("#/drivers/2025-monaco")).toEqual({ page: "group", group: "drivers", race: "2025-monaco" });
    expect(parse("#/drivers/strengths")).toEqual({ page: "lost" });
    expect(parse("#/how-well?state=failed")).toMatchObject({ page: "works" });
    for (const wrong of ["#/nothing", "#/replay/2025-nowhere", "#/drivers/pace/2025-nowhere", "#/drivers/2019-monaco"]) expect(parse(wrong)).toEqual({ page: "lost" });
    expect(parse("")).toEqual({ page: "home" });
    expect(parse(featureLink("replay", "2025-monaco"))).toMatchObject({ page: "replay", race: "2025-monaco" });
  });
  it("every feature names its check, its needs and its weakness, and two others that exist", () => {
    expect(Object.keys(long)).toEqual(Object.keys(features));
    for (const f of Object.values(long)) for (const s of [f.check, f.least, f.weakness]) whole(s);
    for (const f of Object.values(features)) {
      expect(f.related).toHaveLength(2);
      for (const r of f.related) expect(Object.keys(features)).toContain(r);
    }
  });
});
