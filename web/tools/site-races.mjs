// Which cars can be simulated in the races that only the website shows: node tools/site-races.mjs <race> ... The same code and the same rule as tools/check-strategy.mjs, without any score. Prints JSON, for scripts/150_site_races.py.
import { readFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { isMainThread, parentPort, Worker } from "node:worker_threads";

registerHooks({ resolve: (name, from, next) => next(/^\.\.?\//.test(name) && !/\.\w+$/.test(name) ? `${name}.ts` : name, from) });
if (!isMainThread) {
  const S = await import("../src/lib/strategy.ts"), P = await import("../src/lib/plans.ts");
  parentPort.on("message", (id) => {
    const f = JSON.parse(readFileSync(`public/data/races/${id}-strategy.json`, "utf8")), cars = P.finishers(f), from = P.opening(f);
    const row = (run) => { const why = cars.map((c) => [c, P.doubt(run(c))]), of = (w) => why.filter(([, d]) => d === w).map(([c]) => c).sort(); return { cars: cars.length, outside: of("outside"), too_wide: of("wide") }; };
    parentPort.postMessage([id, f.mixed ? {} : { what_if: row((c) => P.whatIf(f, c, P.openingPlan(f, c))), ...(from ? { game: row((c) => P.played(f, c, S.realPlan(f, c, from).stops)) } : {}) }]);
  });
} else {
  const left = process.argv.slice(2), out = {}, order = [...left];
  await Promise.all(Array.from({ length: 4 }, () => new Promise((done, bad) => {
    const w = new Worker(new URL(import.meta.url)), go = () => { const id = left.shift(); if (id) w.postMessage(id); else { w.terminate(); done(); } };
    w.on("error", bad);
    w.on("message", ([id, v]) => { out[id] = v; go(); });
    go();
  })));
  console.log(JSON.stringify(Object.fromEntries(order.map((id) => [id, out[id]]))));
}
