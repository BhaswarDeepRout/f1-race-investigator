import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { officialOf, officialSay, reasonSay } from "./official";
import { RACES } from "./races";
import { Replay } from "./replay";

const read = (f: string) => JSON.parse(readFileSync(`public/data/races/${f}.json`, "utf8"));
describe("official places", () => {
  it.each(RACES.map(([id]) => id))("%s: every car whose official place is another one than on the road has a reason or moved because of one", (id) => {
    const f = read(id), engine = new Replay(f), road = engine.at(engine.end).cars.map((c) => c.code), result = read(`${id}-report`).cars as { code: string; place: number | null; end: string | null }[], o = officialOf(id);
    const moved = result.filter((c) => road.includes(c.code) && (c.end === "DSQ" || (c.place !== null && c.place !== road.indexOf(c.code) + 1)));
    const said = [...(o?.reasons ?? []), ...(o?.others ?? [])];
    expect(said.map((c) => c.code).sort()).toEqual(moved.map((c) => c.code).sort());
    for (const c of said) {
      expect(c.road).toBe(road.indexOf(c.code) + 1);
      expect(c.official).toBe(result.find((x) => x.code === c.code)!.place ?? null);
      expect(officialSay(id, c.code, (x) => x)).toMatch(/^Officially .*[a-z]\.$/);
      expect(officialSay(id, c.code, (x) => x)).not.toMatch(/undefined|because  |null/);
    }
  });
  it("says that the stewards took a lap away from Sainz in Britain 2026", () => {
    const s = officialOf("2026-british")!.reasons.find((r) => r.code === "SAI")!;
    expect(s).toMatchObject({ road: 13, official: 17, driven: 52, laps: 1 });
    expect(reasonSay(s)).toBe("The stewards took one of the 52 laps away, for overtaking the safety car.");
  });
});
