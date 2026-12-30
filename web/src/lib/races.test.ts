import { numberOf } from "./grid";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { answer, files, setRaces, setRosters, understand, type Kind, type Plan, type ReportFile } from "./ask";
import type { Circuit, HomeRace, RaceFile, Roster } from "./data";
import { teamOf, personOf } from "./grid";
import { LIST, nothingFor, placeOf, raceOfDay, seeOne } from "./races";
import { Replay } from "./replay";
import grid from "./grid.json";

const read = <T,>(p: string) => JSON.parse(readFileSync(`public/data/${p}`, "utf8")) as T, KINDS = ["driver-or-car", "fit", "forecast", "following", "setup", "safety", "what-if", "strategist"];
const src = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((f) => (f.isDirectory() ? src(`${dir}/${f.name}`) : /\.tsx?$/.test(f.name) && !/\.test\./.test(f.name) ? [`${dir}/${f.name}`] : []));

describe("the list of races", () => {
  it("is in the order of the calendar, and no page names a race by its id", () => {
    expect(LIST.map((r) => [r.year, r.round])).toEqual([...LIST].map((r) => [r.year, r.round]).sort((a, b) => a[0] - b[0] || a[1] - b[1]));
    expect(new Set(LIST.map((r) => r.id)).size).toBe(LIST.length);
    for (const f of src("src")) expect(readFileSync(f, "utf8"), f).not.toMatch(/"20\d\d-[a-z-]+"/);
  });
  it("offers another race on another day, and the nearest race where a page has nothing", () => {
    expect(new Set(LIST.map((_, d) => raceOfDay(d))).size).toBe(LIST.length);
    for (const r of LIST) for (const k of KINDS) if (nothingFor(k, r.id)) expect(nothingFor(k, seeOne(k, r.id)!.id)).toBe(false);
    for (const r of LIST) expect(placeOf(r.event)).toBe(r.place);
  });
  it("takes the nearest race by its date, and one of the same season first", () => {
    const has = (id: string) => LIST.some((r) => r.id === id), au = "2025-australian";
    if (has(au) && has("2025-saudi-arabian")) expect(seeOne("fit", au)!.id).toBe("2025-saudi-arabian");
    for (const r of LIST) for (const k of KINDS) {
      const it = seeOne(k, r.id)!, far = (x: { date: string }) => Math.abs(Date.parse(x.date) - Date.parse(r.date)), all = LIST.filter((x) => !nothingFor(k, x.id)), same = all.filter((x) => x.year === r.year);
      expect(Number.isFinite(far(it)), r.id).toBe(true);
      if (same.length) expect(it.year, `${k} ${r.id}`).toBe(r.year);
      for (const x of same.length ? same : all) expect(far(it), `${k} ${r.id}: ${it.id} or ${x.id}`).toBeLessThanOrEqual(far(x));
    }
    // Where a whole season has nothing, the nearest date decides, not the place in the list.
    const made = (id: string, year: number, date: string, empty: string[] = []) => ({ ...LIST[0], id, year, date, empty });
    const list = [made("a", 2024, "2024-11-03"), made("b", 2025, "2025-03-16", ["fit"]), made("c", 2026, "2026-03-08")];
    expect(seeOne("fit", "b", list)!.id).toBe("a");
    expect(seeOne("fit", "b", [made("a", 2024, "2024-03-01"), list[1], list[2]])!.id).toBe("c");
  });
});

describe.each(LIST.map((r) => [r.id, r] as const))("%s", (id, r) => {
  const film = read<RaceFile>(`races/${id}.json`), home = read<HomeRace>(`home/${id}.json`), circuit = read<Circuit>(`circuits/${id}.json`);
  it("has its own circuit of that year, and a driver and a team for everyone", () => {
    expect([circuit.year, circuit.event, film.year, film.event, home.year]).toEqual([r.year, r.event, r.year, r.event, r.year]);
    const season = (grid as unknown as Record<string, { drivers: Record<string, unknown>; teams: Record<string, unknown> }>)[r.year];
    for (const d of film.drivers) { expect(season.drivers[d.code], d.code).toBeDefined(); expect(season.teams[d.team], d.team).toBeDefined(); expect(personOf(r.year, d.code).number).toBeGreaterThan(0); expect(teamOf(r.year, d.team).main).toMatch(/^#/); }
    const later = read<{ year: number; laps: Record<string, unknown> }>(`ghosts/${id}.json`);
    expect(later).toBeDefined();
    expect(existsSync(`public/data/races/${id}-report.json`)).toBe(true);
  });
  it("starts in the order of the grid, with the cars from the pit lane last", () => {
    const report = read<ReportFile>(`races/${id}-report.json`), engine = new Replay(film), first = engine.at(0.1).cars.map((c) => c.code);
    const grid = Object.fromEntries((report as unknown as { cars: { code: string; grid: number | null }[] }).cars.map((c) => [c.code, c.grid])), lane = film.pit_lane ?? [];
    const placed = first.filter((c) => grid[c] && !lane.includes(c)), order = [...placed].sort((a, b) => grid[a]! - grid[b]!);
    expect(placed.length, "cars on the grid").toBeGreaterThan(10);
    expect(first.slice(first.length - lane.length).sort()).toEqual([...lane].sort());
    // A car that was slow off the line may be a slot out of place at the first reading.
    placed.forEach((c, i) => expect(Math.abs(order.indexOf(c) - i), `${c}: ${placed.join(" ")}`).toBeLessThanOrEqual(3));
  });
  it("answers the usual questions in whole sentences", () => {
    setRaces(LIST); setRosters(read<Roster[]>("rosters.json"));
    const report = read<ReportFile>(`races/${id}-report.json`), people = Object.keys(home.teams), ask = (p: Plan) => answer(p, report, files(p).length ? read(files(p)[0]) : null).say;
    const plans: Plan[] = [...(["winner", "podium", "retired", "fastest", "laps", "crew", "pace", "luck", "flags", "passes", "turning", "limits", "mistakes", "weather", "standings", "lead", "lost", "crashed"] as Kind[]).map((kind) => ({ kind, race: id, who: null })),
      ...(["place", "grid", "stops", "passes", "gained", "led", "points", "own-lap", "start", "last-tyre", "perfect"] as Kind[]).flatMap((kind) => people.map((who) => ({ kind, race: id, who })))];
    for (const p of plans) { const s = ask(p); expect(s, JSON.stringify(p)).toMatch(/^[A-Z0-9ÉÜ].*[.!]$/s); expect(s, JSON.stringify(p)).not.toMatch(/undefined|NaN|null|Infinity|\bhe\b|\bshe\b|\bhis\b|\bher\b/); }
    for (const w of r.words) { const p = understand(`Who won in ${w} ${r.year}?`, LIST[0].id); expect(p.kind, w).toBe("winner"); expect((p as Plan).race, w).toBe(id); }
  });
  it("tells places with similar names apart, and still helps with a spelling mistake", () => {
    setRaces(LIST);
    const race = (q: string) => (understand(q, LIST[0].id) as Plan).race, has = (id: string) => LIST.some((r) => r.id === id);
    for (const [q, id] of [["Who won in Austin 2025?", "2025-united-states"], ["Who won in Austria 2025?", "2025-austrian"], ["Who won in Australia 2025?", "2025-australian"], ["Who won in Silverstoen 2025?", "2025-british"], ["Who won in Hungray 2025?", "2025-hungarian"]]) if (has(id)) expect(race(q), q).toBe(id);
  });
  it("a stand-in keeps the number of each team", () => {
    expect(numberOf({ year: 2024, code: "BEA", team: "Haas F1 Team" })).toBe(50);
    expect(numberOf({ year: 2025, code: "BEA", team: "Haas F1 Team" })).toBe(87);
  });
});
