// Does the race simulation gain anything from what it knows about tyres? The website's own code, with no, half and full tyre effects: node tools/check-tyres.mjs choose | look | locked.
// choose: 2022 and 2023, to results/round2_part3_choices.json. look: 2024 and 2025 without the app's races, and those on their own, to results/round2_part3_look.json. Needs scripts/55_strategy_data.py first.
import { existsSync, readdirSync, readFileSync, renameSync, writeFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { homedir } from "node:os";
import { join } from "node:path";
import { isMainThread, parentPort, Worker } from "node:worker_threads";

registerHooks({ resolve: (name, from, next) => next(/^\.\.?\//.test(name) && !/\.\w+$/.test(name) ? `${name}.ts` : name, from) });
const DATA = process.env.F1DATA ?? join(homedir(), "f1data"), FROM = join(DATA, "strategy"), APP = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"], WAYS = [0, 0.5, 1];
const S = await import("../src/lib/strategy.ts"), P = await import("../src/lib/plans.ts");
const mean = (a) => a.reduce((x, y) => x + y, 0) / Math.max(1, a.length), round = (v, d = 4) => +v.toFixed(d);

/** The same race with a part `x` of the tyre effects. What is left out is the same for every tyre and age: the average cost of the tyres that were really used up to then. */
function weaker(f, x) {
  const less = (j, upto) => {
    if (!j) return j;
    const cost = Object.values(f.cars).flatMap((c) => [...c.tyre].slice(0, upto).flatMap((k, i) => (j.kinds[k] ? [j.kinds[k][0] + (j.kinds[k][1] * c.age[i]) / 10] : []))), c = mean(cost);
    return { ...j, kinds: Object.fromEntries(Object.entries(j.kinds).map(([k, [base, wear]]) => [k, [(1 - x) * c + x * base, x * wear]])) };
  };
  return { ...f, whole: less(f.whole, f.total), known: f.known.map((j, i) => less(j, i + 1)) };
}
/** Average miss in places over the finishers of one race, for each strength of the tyres: as "what if" drives the real plan, and as the game does. */
function race({ file, runs }) {
  const f = JSON.parse(readFileSync(join(FROM, file), "utf8"));
  if (f.mixed) return null;
  const out = { race: f.id, year: f.year, what_if: { nothing: [] }, game: { nothing: [] } }, codes = P.finishers(f), from = P.opening(f);
  for (const x of WAYS) {
    const g = weaker(f, x);
    out.what_if[x] = []; out.game[x] = [];
    for (const code of codes) {
      const c = f.cars[code], real = S.finish(f, code, c.end, 0).place, add = (k, place, start) => { out[k][x].push(Math.abs(place - real)); if (x === 1) out[k].nothing.push(Math.abs(S.placeAt(f, code, start, c.end[start - 1]) - real)); };
      const r = P.whatIf(g, code, P.openingPlan(f, code)); // the plan it is compared with is the one of the page
      add("what_if", P.compare(g, code, S.realPlan(g, code, r.from), S.realPlan(g, code, r.from), r.from, "whole", runs).real.mid, r.from);
      if (from) { const plan = S.realPlan(g, code, from); add("game", P.compare(g, code, plan, plan, from, "known", runs).real.mid, from); }
    }
  }
  for (const k of ["what_if", "game"]) for (const x of Object.keys(out[k])) out[k][x] = mean(out[k][x]);
  return out;
}
if (!isMainThread) parentPort.on("message", (job) => parentPort.postMessage(race(job)));
else {
  const mode = process.argv[2], app = (f) => APP.includes(f.replace(".json", "")), done_ = join(DATA, "shared", `part3_tyres_${mode}.json`), rows = existsSync(done_) ? JSON.parse(readFileSync(done_, "utf8")) : [];
  const files = readdirSync(FROM).filter((f) => (mode === "locked" ? new RegExp(`^${process.env.F1_LAST}`) : mode === "choose" ? /^202[23]/ : /^202[45]/).test(f) && !rows.some((r) => `${r.race}.json` === f));
  // Every finished race is kept, so that a stopped run goes on where it was. TASKS sets the number of processes.
  const keep = (r) => { rows.push(r); writeFileSync(`${done_}.part`, JSON.stringify(rows)); renameSync(`${done_}.part`, done_); };
  await Promise.all(Array.from({ length: +(process.env.TASKS ?? 2) }, () => new Promise((done, bad) => {
    const w = new Worker(new URL(import.meta.url)), go = () => { const file = files.shift(); if (file) w.postMessage({ file, runs: 100 }); else w.terminate().then(done); };
    w.on("error", bad); w.on("message", (r) => { if (r) keep(r); go(); }); go();
  })));
  rows.sort((a, b) => (a.race < b.race ? -1 : 1));
  if (mode === "locked") process.exit(0); // the locked test reads the rows itself
  const ranged = (v) => { const luck = S.dice(7, [0]), m = Array.from({ length: 4000 }, () => mean(v.map(() => v[Math.floor(luck.pass() * v.length)]))); return { value: round(mean(v)), low: round(S.quantile(m, 0.025)), high: round(S.quantile(m, 0.975)), cases: v.length }; };
  const name = `../results/round2_part3_${mode === "choose" ? "choices" : "look"}.json`, all = JSON.parse(readFileSync(name, "utf8")), own = rows.filter((r) => app(r.race)), q = rows.filter((r) => !app(r.race));
  for (const [k, id] of [["what_if", "what-if"], ["game", "strategist"]]) {
    const of = (x) => q.map((r) => r[k][x]), gain = (x, than) => ranged(q.map((r) => r[k][than] - r[k][x])), ways = ["nothing", ...WAYS], miss = Object.fromEntries(ways.map((x) => [x, round(mean(of(x)))]));
    const best = WAYS.reduce((a, b) => (miss[b] < miss[a] ? b : a));
    all[id] = mode === "choose"
      ? { seasons: [2022, 2023], cases: q.length, miss, page_now: "1", best: String(best), best_better_than: Object.fromEntries(ways.filter((x) => x !== best).map((x) => [x, gain(best, x)])), full_better_than_none: gain(1, 0) }
      : { cases: q.length, miss, full_better_than: { nothing: gain(1, "nothing"), 0: gain(1, 0), 0.5: gain(1, 0.5) }, app_races: Object.fromEntries(own.map((r) => [r.race, Object.fromEntries(ways.map((x) => [x, round(r[k][x], 2)]))])) };
    console.log(id, JSON.stringify(all[id]));
  }
  writeFileSync(name, JSON.stringify(all, null, 1) + "\n");
}
