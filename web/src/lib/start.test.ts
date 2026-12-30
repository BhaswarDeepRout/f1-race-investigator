import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { RaceFile } from "./data";
import { Replay } from "./replay";
import { START, startOf } from "./start";

const whole = JSON.parse(readFileSync("public/data/races/2026-miami.json", "utf8")) as RaceFile, part = startOf(whole);
describe("the first minutes of a race", () => {
  it("are a small part of the whole", () => expect(JSON.stringify(part).length).toBeLessThan(JSON.stringify(whole).length / 3));
  it("show exactly what the whole race shows", () => {
    const a = new Replay(part), b = new Replay(whole);
    for (const t of [0, 2, 10, 61.5, 180, START - 4]) {
      expect(a.at(t)).toEqual(b.at(t));
      for (const c of b.codes) expect(a.drawn(c, t)).toBe(b.drawn(c, t));
    }
    expect(a.ready).toBeLessThan(START);
    expect(a.end).toBe(b.end);
  });
  it("become the whole race when the rest arrives", () => {
    const a = new Replay(part), b = new Replay(whole);
    a.fill(whole);
    expect(a.ready).toBe(b.end);
    for (const t of [30, 1000, 4000, b.end]) expect(a.at(t)).toEqual(b.at(t));
  });
});
