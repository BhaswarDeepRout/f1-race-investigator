// The race simulation against real races, with the website's own code: node tools/check-strategy.mjs tune | check. Needs scripts/55_strategy_data.py first.
// tune: 2022 and 2023, to choose how much runs differ. check: 2024 and 2025 without the three races of the app, and then those three, each on its own. Writes results/strategy_check.json.
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { homedir } from "node:os";
import { join } from "node:path";
import { isMainThread, parentPort, Worker } from "node:worker_threads";

registerHooks({ resolve: (name, from, next) => next(/^\.\.?\//.test(name) && !/\.\w+$/.test(name) ? `${name}.ts` : name, from) });
const FROM = join(homedir(), "f1data", "strategy"), APP = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];
const S = await import("../src/lib/strategy.ts"), P = await import("../src/lib/plans.ts");
const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length), round = (v, d = 3) => +v.toFixed(d);

/** All cases of one race. `kinds`: what the pages show, every stop, or the game. */
function cases({ file, runs, kinds, noise }) {
  const f = JSON.parse(readFileSync(join(FROM, file), "utf8")), rows = [];
  if (noise) for (const k of Object.keys(noise)) Object.assign(S.NOISE[k], noise[k]);
  for (const code of P.finishers(f)) {
    const c = f.cars[code], real = S.finish(f, code, c.end, 0), row = (kind, from, more) => rows.push({ kind, race: f.id, mixed: f.mixed, code, real: real.place, before: S.placeAt(f, code, from, c.end[from - 1]), ...more });
    const shown = (r) => ({ place: r.real.mid, low: r.real.low, high: r.real.high, doubt: P.doubt(r) });
    // The real plan as the pages drive it: 200 runs, with the plan that "what if" opens with, and from the first lap of the game.
    if (kinds.includes("page")) { const r = P.whatIf(f, code, P.openingPlan(f, code)); row("page", r.from, shown(r)); }
    if (kinds.includes("game") && P.opening(f)) { const from = P.opening(f); row("game", from, shown(P.played(f, code, S.realPlan(f, code, from).stops))); }
    // Every normal tyre stop on a clear track: from the lap before it to the end, with everything the car really did afterwards.
    if (kinds.includes("stops")) for (const v of c.visits) {
      const n = v.lap - 1;
      if (v.kind !== "stop" || v.why || n < 3 || !"gy".includes(f.states[v.lap - 1]) || !f.known[n - 1]) continue;
      for (const [kind, sight] of [["whole", "whole"], ["early", n]]) {
        const plan = S.realPlan(f, code, n), places = S.many(f, code, plan, n, c.end[n - 1], runs, sight).map((x) => x.place);
        // Times are compared after the same number of laps.
        const times = Array.from({ length: Math.min(runs, 60) }, (_, i) => S.drive(f, code, plan, n, c.end[n - 1], real.laps, sight, S.dice(i + 1, f.spread, sight === "whole" ? S.NOISE.whole : S.NOISE.known)).end[real.laps - n - 1]);
        row(kind, n, { place: S.quantile(places, 0.5), low: Math.floor(S.quantile(places, 0.1)), high: Math.ceil(S.quantile(places, 0.9)), time: S.quantile(times, 0.5) - real.time, tl: S.quantile(times, 0.1) - real.time, th: S.quantile(times, 0.9) - real.time });
      }
    }
  }
  return rows;
}

if (!isMainThread) parentPort.on("message", (job) => parentPort.postMessage(cases(job)));
else {
  const workers = Array.from({ length: 7 }, () => new Worker(new URL(import.meta.url)));
  const all = async (files, job) => {
    const left = [...files], rows = [];
    await Promise.all(workers.map((w) => new Promise((done, bad) => {
      const go = () => { const file = left.shift(); if (file) w.postMessage({ file, ...job }); else { w.removeAllListeners("message"); done(); } };
      w.removeAllListeners("error");
      w.on("error", bad);
      w.on("message", (r) => { rows.push(...r); go(); });
      go();
    })));
    return rows;
  };
  const files = readdirSync(FROM), app = (f) => APP.includes(f.replace(".json", "")), of = (years) => files.filter((f) => years.test(f) && !app(f));
  /** Mean over races of each race's mean, with a 95% range from resampling races. */
  const ranged = (rows, value) => {
    const by = new Map();
    for (const r of rows) by.set(r.race, [...(by.get(r.race) ?? []), value(r)]);
    const m = [...by.keys()].sort().map((k) => mean(by.get(k))), luck = S.dice(7, [0]), means = Array.from({ length: 4000 }, () => mean(m.map(() => m[Math.floor(luck.pass() * m.length)])));
    return { value: round(mean(m)), low: round(S.quantile(means, 0.025)), high: round(S.quantile(means, 0.975)) };
  };
  const miss = (r) => Math.abs(r.place - r.real), still = (r) => Math.abs(r.before - r.real), inside = (r) => +(r.real >= r.low && r.real <= r.high);
  const report = (rows) => ({
    races: new Set(rows.map((r) => r.race)).size, cases: rows.length, place_miss: ranged(rows, miss), nothing_changes_place_miss: ranged(rows, still), better_than_nothing_changes: ranged(rows, (r) => still(r) - miss(r)),
    exact_place: round(mean(rows.map((r) => +(miss(r) < 0.5)))), within_range: round(mean(rows.map(inside))), range_places: round(mean(rows.map((r) => r.high - r.low)), 2),
    ...(rows[0]?.time === undefined ? {} : { time_miss_s: ranged(rows, (r) => Math.abs(r.time)), time_lean_s: round(mean(rows.map((r) => r.time)), 2), time_within_range: round(mean(rows.map((r) => +(r.tl <= 0 && r.th >= 0)))) }),
    ...(rows[0]?.doubt === undefined ? {} : { refused: round(mean(rows.map((r) => +!!r.doubt))), place_miss_of_the_others: round(mean(rows.filter((r) => !r.doubt).map(miss))) }),
  });
  /** One race of the app: plain means, and the cars for which no place is shown. */
  const one = (rows) => ({ cars: rows.length, place_miss: round(mean(rows.map(miss)), 2), nothing_changes: round(mean(rows.map(still)), 2), inside: rows.filter(inside).length, outside: rows.filter((r) => r.doubt === "outside").map((r) => r.code).sort(), too_wide: rows.filter((r) => r.doubt === "wide").map((r) => r.code).sort() });
  if (process.argv[2] === "tune") {
    const offered = async (job) => (await all(of(/^202[23]/), { runs: 60, ...job })).filter((r) => !r.mixed);
    for (const [level, lap, wear] of [[0.05, 0.3, 0.1], [0.08, 0.3, 0.15], [0.1, 0.35, 0.2]]) { const r = report(await offered({ kinds: ["page"], noise: { whole: { level, lap, wear } } })); console.log("whole", level, lap, wear, "miss", r.place_miss.value, "in range", r.within_range, "places", r.range_places, "refused", r.refused); }
    for (const [level, lap, wear] of [[0.08, 0.2, 0.15], [0.12, 0.25, 0.2], [0.15, 0.3, 0.25]]) { const r = report(await offered({ kinds: ["game"], noise: { known: { level, lap, wear } } })); console.log("game", level, lap, wear, "miss", r.place_miss.value, "in range", r.within_range, "places", r.range_places, "refused", r.refused); }
  } else {
    const rows = await all(of(/^202[45]/), { runs: 200, kinds: ["page", "stops", "game"] }), shown = await all(files.filter(app), { runs: 200, kinds: ["page", "game"] });
    const four = (mixed) => { const at = (k) => report(rows.filter((r) => r.kind === k && r.mixed === mixed)); return { every_stop_judged_from_the_whole_race: at("whole"), every_stop_judged_before_it: at("early"), what_the_page_shows: at("page"), game: at("game") }; };
    const out = {
      runs: 200, noise: S.NOISE, widest_range: P.WIDE, offered: "races on dry-weather tyres only, or on wet-weather tyres only", unseen: four(false), races_with_both_kinds_not_offered: four(true),
      app_races: Object.fromEntries(APP.map((id) => [id, { what_if: one(shown.filter((r) => r.race === id && r.kind === "page")), game: one(shown.filter((r) => r.race === id && r.kind === "game")) }])),
    };
    writeFileSync("../results/strategy_check.json", JSON.stringify(out, null, 1) + "\n");
    console.log(JSON.stringify(out, null, 1));
  }
  for (const w of workers) await w.terminate();
}
