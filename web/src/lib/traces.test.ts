import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import type { Traces } from "./data";
import { speedOf } from "./telemetry";

// The source is telemetry, which is too large to publish, so it is on the computer that builds the files and not in the repo: python scripts/31_trace_source.py
const SOURCE = process.env.F1_TRACE_SOURCE ?? join(homedir(), "f1data", "shared", "trace-source");
type Source = Record<string, { speed: number[]; raw: (number | null)[]; time: number[] }>;
const json = <T,>(p: string) => JSON.parse(readFileSync(p, "utf8")) as T;

it("reads hard braking exactly, in the format the build script writes", () => {
  // 311 to 147 km/h in one step, the smallest and the largest number: the text comes from pack_speed in Python (see tests/test_circuit_and_replay.py)
  expect([...speedOf({ speed: "Jgy+BQAA//8=" })].map((v) => Math.round(v * 10) / 10)).toEqual([311, 147, 0, 6553.5]);
});

describe.skipIf(!existsSync(SOURCE)).each(["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"])("saved laps of %s, unpacked by the website", (id) => {
  const saved = json<Traces>(`public/data/races/${id}-traces.json`), source: Source = existsSync(SOURCE) ? json<Source>(join(SOURCE, `${id}.json`)) : {}; // this line also runs when the tests are skipped
  const laps = Object.entries(saved.laps).flatMap(([code, list]) => list.map((t) => ({ name: `${code} ${t.lap}`, speed: speedOf(t) })));

  it("hold every lap that the source has", () => expect(laps.map((l) => l.name).sort()).toEqual(Object.keys(source).sort()));

  it("are within 0.1 km/h of the source at every point", () => {
    const wrong = laps.map(({ name, speed }) => ({ name, by: Math.max(...source[name].speed.map((v, i) => Math.abs(v - speed[i]))) })).filter((x) => !(x.by <= 0.1));
    expect(wrong).toEqual([]);
  });

  it("are the plain readings wherever none was missing", () => {
    const wrong = laps.filter(({ name, speed }) => source[name].raw.some((v, i) => v !== null && !(Math.abs(v - speed[i]) <= 0.1))).map((l) => l.name);
    expect(wrong).toEqual([]);
  });
});
