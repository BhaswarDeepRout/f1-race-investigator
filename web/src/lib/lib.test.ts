import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { helmet, patternOf, type Who } from "./art";
import { apart, CLEAR, contrast, onBlack, pairColors } from "./color";
import type { Calendar, Circuit, HomeRace, RaceFile, Traces } from "./data";
import { lapTime, sentence } from "./format";
import grid from "./grid.json";
import { personOf, teamOf } from "./grid";
import { BEHIND, Replay } from "./replay";
import { read as valueAt } from "./surface";
import { cornerGroups, speedOf, timeOf } from "./telemetry";
import { labelBox, type Box } from "./mapview";
import { Track } from "./track";
import { daysUntil, nextWeekend } from "./weekend";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T;
const ids = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];

/** Change everything in the file that happened after a moment. */
function changeFuture(f: RaceFile, clock: number): RaceFile {
  const g = structuredClone(f);
  const later = (v: number) => (v > clock ? v + 1000 : v);
  for (const d of g.drivers) {
    const b = Buffer.from(d.moves, "base64");
    for (let i = Math.floor(clock * f.hz); i < b.length; i++) b[i] = 7;
    d.moves = b.toString("base64");
    d.until = later(d.until);
    d.laps.time = d.laps.time.map((v, i) => (d.laps.end[i] > clock ? 1 : v));
    d.laps.tyre = d.laps.tyre.map((v, i) => (i > 0 && d.laps.end[i - 1] > clock ? "S" : v));
    d.laps.age = d.laps.age.map((v, i) => (i > 0 && d.laps.end[i - 1] > clock ? 99 : v));
    d.pits = d.pits.map((p) => (p.at > clock ? { ...p, at: p.at + 1000, out: p.out + 1000, kind: "changed" } : { ...p, out: later(p.out) }));
    d.laps.end = d.laps.end.map(later);
  }
  g.status = g.status.map((s) => (s.at > clock ? { at: s.at + 1000, status: "red flag" } : s));
  g.messages = g.messages.map((m) => (m.at > clock ? { ...m, at: m.at + 1000, text: "CHANGED" } : m));
  g.weather = g.weather.map((w) => (w.at > clock ? { ...w, rain: !w.rain, track: 99 } : w));
  return g;
}

describe.each(ids)("replay of %s", (id) => {
  const file = read<RaceFile>(`races/${id}.json`);
  const traces = read<Traces>(`races/${id}-traces.json`);
  const replay = new Replay(file);

  it("shows nothing that happens after the clock", () => {
    for (const share of [0, 0.03, 0.2, 0.35, 0.5, 0.77, 0.95]) {
      const clock = share * replay.end + 0.3;
      const other = new Replay(changeFuture(file, clock));
      expect(other.at(clock)).toEqual(replay.at(clock));
      expect(other.flagsSoFar(clock)).toEqual(replay.flagsSoFar(clock));
      const late = structuredClone(traces);
      for (const list of Object.values(late.laps)) for (const t of list) if (t.end > clock) t.time = 1;
      expect(other.bestSoFar(late, clock)).toEqual(replay.bestSoFar(traces, clock));
    }
  });

  it("draws the smoothed cars without looking past the clock either", () => {
    // Many moments, because smoothing reaches furthest just before the next reading.
    for (let clock = 0; clock < replay.end; clock += 97.13) {
      const other = new Replay(changeFuture(file, clock));
      for (const c of replay.codes) expect(other.drawn(c, clock)).toBe(replay.drawn(c, clock));
    }
  });

  it("smooths only a little, and never backwards", () => {
    for (const c of replay.codes) {
      let before = -1, off = 0, n = 0;
      for (let t = BEHIND; t < replay.end; t += 3.1) {
        const at = replay.drawn(c, t);
        expect(at).toBeGreaterThanOrEqual(before - 1e-6);
        before = at;
        off += Math.abs(at - replay.laps(c, t)) * file.length;
        n++;
      }
      expect(off / n).toBeLessThan(4);
    }
  });

  it("has a gap chart that is exact at the end of every sector, on every lap", () => {
    for (const list of Object.values(traces.laps)) for (const t of list) {
      const speed = speedOf(t), time = timeOf(speed, t, traces.sectors);
      expect(speed.length).toBe(512);
      expect(Math.max(...speed)).toBeLessThan(380);
      expect(time.at(-1)).toBeCloseTo(t.time, 3);
      if (t.splits) traces.sectors.forEach((s, i) => expect(Math.abs(valueAt(time, s) - t.splits![i])).toBeLessThan(0.03));
      for (let i = 1; i < time.length; i++) expect(time[i]).toBeGreaterThan(time[i - 1]);
    }
  });

  it("has the right winner and everyone at the end", () => {
    const s = replay.at(replay.end);
    const winner = file.drivers.filter((d) => d.laps.end.length === file.total_laps).sort((a, b) => a.laps.end.at(-1)! - b.laps.end.at(-1)!)[0];
    expect(s.over).toBe(true);
    expect(s.cars[0].code).toBe(winner.code);
    expect(new Set(s.cars.map((c) => c.order)).size).toBe(file.drivers.length);
  });

  it("agrees with the lap table on the order as the leader ends each lap", () => {
    for (let lap = 2; lap < file.total_laps; lap += 7) {
      const ends = file.drivers.map((d) => d.laps.end[lap - 1]).filter((x) => x !== undefined);
      const s = replay.at(Math.min(...ends) + BEHIND + 0.01);
      const lead = file.drivers.find((d) => d.laps.end[lap - 1] === Math.min(...ends))!;
      expect(s.cars[0].code).toBe(lead.code);
      expect(s.lap).toBe(lap + 1);
    }
  });

  it("cars never move backwards", () => {
    for (const c of replay.codes) {
      let before = -1;
      for (let t = 0; t < replay.end; t += 13.7) {
        const now = replay.laps(c, t);
        expect(now).toBeGreaterThanOrEqual(before);
        before = now;
      }
    }
  });
});

describe("track", () => {
  const files = readdirSync("public/data/circuits");
  it.each(files)("%s closes as a circuit and opens into a line of the same length", (f) => {
    const c = read<Circuit>(`circuits/${f}`);
    const t = new Track(c.points);
    const map = t.shape(0), line = t.shape(1);
    expect(Math.hypot(map.at(-2)!, map.at(-1)!)).toBeLessThan(c.length * 0.002);
    expect(line.at(-1)).toBeCloseTo(0, 6);
    expect(line.at(-2)).toBeCloseTo(t.length, 6);
    expect(Math.abs(t.length / c.length - 1)).toBeLessThan(0.025);
    const groups = cornerGroups(c.corners), names = groups.map((g) => g.name);
    expect(groups.length).toBeGreaterThanOrEqual(3);
    expect(groups.length).toBeLessThanOrEqual(6);
    expect(new Set(names).size).toBe(names.length);
    for (const q of c.corners) expect(groups.some((g) => g.from <= q.at && q.at <= g.to)).toBe(true);
  });
});

describe("small things", () => {
  it("picks the weekend from the calendar", () => {
    const cal = read<Calendar>("calendar.json");
    expect(nextWeekend(cal, new Date(2026, 11, 26, 1))?.place).toBe("Sakhir");
    expect(nextWeekend(cal, new Date(2027, 2, 14, 23))?.place).toBe("Sakhir");
    expect(nextWeekend(cal, new Date(2027, 2, 15, 1))?.place).toBe("Jeddah");
    expect(nextWeekend(cal, new Date(2027, 11, 13, 1))).toBeNull();
    expect(daysUntil("2027-03-14", new Date(2026, 11, 26, 1))).toBe(78);
  });
  it("has a circuit for every weekend of the calendar, Madrid too, with a length close to the official one", () => {
    const cal = read<Calendar & { note: string }>("calendar.json");
    expect(cal.note).not.toMatch(/locked/);
    for (const r of cal.races) {
      const c = read<Circuit & { outline_length: number }>(`circuits/${r.circuit}.json`);
      expect(Math.abs(c.outline_length / c.length - 1), r.circuit!).toBeLessThan(0.02);
    }
    const madrid = read<Circuit>(`circuits/${cal.races.find((r) => r.place === "Madrid")!.circuit}.json`);
    expect([madrid.event, madrid.year, madrid.own]).toEqual(["Spanish Grand Prix", 2026, true]);
  });
  it("groups the corners of São Paulo as a fan would", () => {
    expect(cornerGroups(read<Circuit>("circuits/2024-sao-paulo.json").corners).map((g) => g.name)).toEqual(["Turns 1 to 3", "Turns 4 and 5", "Turns 6 to 9", "Turns 10 and 11", "Turns 12 to 15"]);
  });
  it("names the driver who was punished", () => {
    const said = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => read<HomeRace>(`home/${id}.json`).incident!).map((i) => [i.who, i.cars.includes(i.who!)]);
    expect(said).toEqual([["PIA", true], ["TSU", true], ["GAS", true]]);
  });
  it("text meets WCAG AA on black and on every red", () => {
    const css = readFileSync("src/app.css", "utf8"), v = Object.fromEntries([...css.match(/:root \{([^}]*)\}/)![1].matchAll(/--([\w-]+): (#\w{6})/g)].map((m) => [m[1], m[2]]));
    for (const under of ["black", "panel", "panel2", "red", "red2", "red3", "red4"]) expect(contrast("#ffffff", v[under]), `white on ${under}`).toBeGreaterThanOrEqual(4.5);
    for (const under of ["black", "panel", "panel2", "red3", "red4", "red"]) expect(contrast(v.text, v[under]), `text on ${under}`).toBeGreaterThanOrEqual(4.5);
    for (const under of ["black", "panel", "panel2"]) for (const t of ["quiet", "fastest", "caution"]) expect(contrast(v[t], v[under]), `${t} on ${under}`).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#c60500", "#ffffff")).toBeGreaterThanOrEqual(4.5);
    expect(contrast(v.black, v.caution)).toBeGreaterThanOrEqual(4.5);
    expect(contrast("#d9b9b7", v.red4)).toBeGreaterThanOrEqual(4.5);
  });
  const lines = ids.map((id) => read<RaceFile>(`races/${id}.json`));
  it("two drivers on one chart always have clearly different colours", () => {
    for (const f of lines) for (const a of f.drivers) for (const b of f.drivers) {
      if (a.code === b.code) continue;
      const p = pairColors(teamOf(f.year, a.team).main, teamOf(f.year, b.team).main);
      expect(apart(p.a, p.b), `${f.id} ${a.code} ${b.code}`).toBeGreaterThanOrEqual(p.name ? 19 : CLEAR);
      for (const c of [p.a, p.b]) { expect(contrast(c, "#0a0a0b")).toBeGreaterThanOrEqual(4.5); expect(contrast(onBlack(c), "#121214")).toBeGreaterThanOrEqual(4.5); }
      if (a.team === b.team) expect(p.name).not.toBeNull();
    }
  });
  it("teammates never wear the same helmet, and every number is the season's own", () => {
    for (const f of lines) {
      const first = new Map<string, Who>();
      for (const d of f.drivers) {
        const mate = first.get(d.team), me: Who = { year: f.year, code: d.code, team: d.team, second: !!mate };
        if (mate) expect(patternOf(me, mate)).not.toBe(patternOf(mate));
        else first.set(d.team, me);
        expect(personOf(f.year, d.code).number).toBe(Number(d.number));
        expect(helmet(me, true)).toContain(`>${d.number}</text>`);
      }
    }
  });
  it("teams with similar colours have clearly different second colours", () => {
    for (const season of Object.values(grid)) {
      const teams = Object.entries(season.teams as Record<string, { main: string; dark: string; accent: string }>);
      for (const [a, x] of teams) for (const [b, y] of teams) if (a < b && apart(x.main, y.main) < 8) expect(Math.max(apart(x.accent, y.accent), apart(x.dark, y.dark)), `${a} and ${b}`).toBeGreaterThan(8);
    }
  });
  it("writes times and messages plainly", () => {
    expect(lapTime(80.472)).toBe("1:20.472");
    expect(lapTime(65.05)).toBe("1:05.050");
    expect(sentence("TURN 1 INCIDENT INVOLVING CARS 81 (PIA) AND 30 (LAW) NOTED - CAUSING A COLLISION")).toBe("Turn 1 incident involving cars 81 (PIA) and 30 (LAW) noted - causing a collision");
    expect(sentence("FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 81 (PIA)")).toBe("FIA stewards: 10 second time penalty for car 81 (PIA)");
  });
});

describe("labels on the map", () => {
  const free = (a: Box, b: Box) => a.x0 >= b.x1 || a.x1 <= b.x0 || a.y0 >= b.y1 || a.y1 <= b.y0;
  const counter = { x0: 20, y0: 14, x1: 260, y1: 80 };
  it("never cover the lap counter, wherever the car is", () => {
    for (let x = 0; x <= 600; x += 7) for (let y = 0; y <= 300; y += 7) for (const before of [-1, 1]) {
      const spot = labelBox(x, y, 46, 600, before, [counter]);
      expect(spot).not.toBeNull();
      expect(free(spot!.box, counter)).toBe(true);
    }
  });
  it("stay on the side they had, and give up when nothing is free", () => {
    expect(labelBox(400, 200, 46, 600, 1, [])!.side).toBe(1);
    expect(labelBox(400, 200, 46, 600, -1, [{ x0: 0, y0: 0, x1: 600, y1: 600 }])).toBeNull();
  });
});
