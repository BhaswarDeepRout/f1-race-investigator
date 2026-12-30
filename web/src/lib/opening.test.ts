import { describe, expect, it } from "vitest";
import { MOST, opening } from "./opening";

describe("the opening text on a phone", () => {
  it("keeps short texts whole", () => expect(opening("Verstappen won. Nobody was close.")).toEqual(["Verstappen won. Nobody was close.", ""]));
  it("cuts only between sentences and loses nothing", () => {
    const text = "Norris was 0.29 s a lap faster than Piastri, over 46 laps that both drove clean on the same kind of tyre. In true race pace Norris was 0.24 s a lap faster as well. On the shared laps, most of it came around turns 1 (0.16 s) and 12 (0.10 s).";
    const [first, rest] = opening(text);
    expect(first).toBe("Norris was 0.29 s a lap faster than Piastri, over 46 laps that both drove clean on the same kind of tyre.");
    expect(`${first} ${rest}`).toBe(text);
  });
  it("shows at least one sentence, however long", () => {
    const long = `${"word ".repeat(MOST + 10).trim()}.`;
    expect(opening(`${long} ${"More words follow here and here and here and here now."}`)[0]).toBe(long);
  });
  it("does not cut inside a number", () => expect(opening(`${"a ".repeat(27)}0.5 s. ${"Then it goes on for more than ten words in all, here."}`)[0]).toMatch(/0\.5 s\.$/));
});
