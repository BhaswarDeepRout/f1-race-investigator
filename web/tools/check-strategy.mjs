// The race simulation against real races, with the website's own code: node tools/check-strategy.mjs tune | check. Needs scripts/55_strategy_data.py first.
// tune: 2022 and 2023, to choose how much runs differ. check: 2024 and 2025 without the three races of the app. Writes results/strategy_check.json.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { createServer } from "vite";

const part = process.argv[2] ?? "check", FROM = join(homedir(), "f1data", "strategy"), APP = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], RUNS = part === "tune" ? 60 : 200;
const server = await createServer({ server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error" });
const S = await server.ssrLoadModule("/src/lib/strategy.ts");
const files = readdirSync(FROM).filter((f) => (part === "tune" ? /^202[23]/ : /^202[45]/).test(f) && !APP.includes(f.replace(".json", ""))).map((f) => JSON.parse(readFileSync(join(FROM, f), "utf8")));
const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length), round = (v, d = 3) => +v.toFixed(d);

/** Every normal tyre stop on a clear track of a car that reached the flag: from the lap before it to the end, with everything it really did afterwards. */
function stopsOf(f) {
  const rows = [];
  for (const [code, c] of Object.entries(f.cars)) {
    if (c.end.length < f.total - 3) continue;
    const real = S.finish(f, code, c.end, 0);
    for (const v of c.visits) {
      const n = v.lap - 1;
      if (v.kind !== "stop" || v.why || n < 3 || !"gy".includes(f.states[v.lap - 1]) || !f.known[n - 1]) continue;
      const before = S.placeAt(f, code, n, c.end[n - 1]), plan = S.realPlan(f, code, n), row = { race: f.id, dry: f.dry, mixed: f.mixed, code, lap: v.lap, real: real.place, before };
      for (const sight of ["whole", n]) {
        const runs = S.many(f, code, plan, n, c.end[n - 1], RUNS, sight), places = runs.map((r) => r.place), key = sight === "whole" ? "whole" : "early", m = real.laps - n;
        // Times are compared after the same number of laps.
        const times = Array.from({ length: Math.min(RUNS, 60) }, (_, i) => S.drive(f, code, plan, n, c.end[n - 1], real.laps, sight, S.dice(i + 1, f.spread, sight === "whole" ? S.NOISE.whole : S.NOISE.known)).end[m - 1]);
        row[key] = { place: S.quantile(places, 0.5), low: S.quantile(places, 0.1), high: S.quantile(places, 0.9), time: S.quantile(times, 0.5) - real.time, tl: S.quantile(times, 0.1) - real.time, th: S.quantile(times, 0.9) - real.time };
      }
      rows.push(row);
    }
  }
  return rows;
}
/** The game: the real plan from the first lap that can be judged, seeing on every lap only what was known. */
function gamesOf(f) {
  const from = f.known.findIndex(Boolean) + 1, rows = [];
  if (!from) return rows;
  for (const [code, c] of Object.entries(f.cars)) {
    if (c.end.length < f.total - 3) continue;
    const real = S.finish(f, code, c.end, 0), runs = S.many(f, code, S.realPlan(f, code, from), from, c.end[from - 1], RUNS, "known"), places = runs.map((r) => r.place);
    rows.push({ race: f.id, dry: f.dry, mixed: f.mixed, code, real: real.place, before: S.placeAt(f, code, from, c.end[from - 1]), place: S.quantile(places, 0.5), low: S.quantile(places, 0.1), high: S.quantile(places, 0.9) });
  }
  return rows;
}
/** Mean over races of each race's mean, with a 95% range from resampling races. */
function ranged(rows, value) {
  const by = new Map();
  for (const r of rows) by.set(r.race, [...(by.get(r.race) ?? []), value(r)]);
  const m = [...by.values()].map(mean), dice = S.dice(7, [0]), means = Array.from({ length: 4000 }, () => mean(m.map(() => m[Math.floor(dice.pass() * m.length)])));
  return { value: round(mean(m)), low: round(S.quantile(means, 0.025)), high: round(S.quantile(means, 0.975)) };
}
const inside = (r, x) => r.real >= Math.floor(x.low) && r.real <= Math.ceil(x.high);
function report(stops, games) {
  const two = (key) => ({
    place_miss: ranged(stops, (r) => Math.abs(r[key].place - r.real)), better_than_nothing_changes: ranged(stops, (r) => Math.abs(r.before - r.real) - Math.abs(r[key].place - r.real)),
    exact_place: round(mean(stops.map((r) => +(Math.abs(r[key].place - r.real) < 0.5)))), within_range: round(mean(stops.map((r) => +inside(r, r[key])))), range_places: round(mean(stops.map((r) => r[key].high - r[key].low)), 2),
    time_miss_s: ranged(stops, (r) => Math.abs(r[key].time)), time_lean_s: round(mean(stops.map((r) => r[key].time)), 2), time_within_range: round(mean(stops.map((r) => +(r[key].tl <= 0 && r[key].th >= 0)))),
  });
  return {
    races: new Set(stops.map((r) => r.race)).size, stops: stops.length, nothing_changes_place_miss: ranged(stops, (r) => Math.abs(r.before - r.real)), nothing_changes_exact: round(mean(stops.map((r) => +(r.before === r.real)))),
    judged_from_the_whole_race: two("whole"), judged_before_the_stop: two("early"),
    game: { cars: games.length, place_miss: ranged(games, (r) => Math.abs(r.place - r.real)), start_place_miss: ranged(games, (r) => Math.abs(r.before - r.real)), better_by: ranged(games, (r) => Math.abs(r.before - r.real) - Math.abs(r.place - r.real)), within_range: round(mean(games.map((r) => +inside(r, r)))), range_places: round(mean(games.map((r) => r.high - r.low)), 2) },
  };
}
const stops = () => files.flatMap(stopsOf), games = () => files.flatMap(gamesOf);
if (part === "tune") {
  // Whole race known: only the runs from before each stop count. Known lap by lap: the game.
  for (const [level, lap, wear] of [[0.05, 0.3, 0.1], [0.1, 0.35, 0.2], [0.15, 0.35, 0.25]]) {
    Object.assign(S.NOISE.whole, { level, lap, wear });
    const w = report(stops().filter((x) => !x.mixed), []).judged_from_the_whole_race;
    console.log("whole", JSON.stringify({ level, lap, wear }), "miss", w.place_miss.value, "in range", w.within_range, "places", w.range_places, "time in range", w.time_within_range);
  }
  for (const [level, lap, wear] of [[0.2, 0.35, 0.35], [0.25, 0.42, 0.42]]) {
    Object.assign(S.NOISE.known, { level, lap, wear });
    const g = report([], games().filter((x) => !x.mixed)).game;
    console.log("game", JSON.stringify({ level, lap, wear }), "miss", g.place_miss.value, "in range", g.within_range, "places", g.range_places);
  }
} else {
  const a = stops(), b = games(), one = (m) => report(a.filter((r) => r.mixed === m), b.filter((r) => r.mixed === m));
  const out = { runs: RUNS, noise: S.NOISE, offered: "races on dry-weather tyres only, or on wet-weather tyres only", ...one(false), races_with_both_kinds_not_offered: one(true) };
  writeFileSync("../results/strategy_check.json", JSON.stringify(out, null, 1) + "\n");
  console.log(JSON.stringify(out, null, 1));
}
await server.close();
