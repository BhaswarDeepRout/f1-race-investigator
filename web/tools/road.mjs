// The order on the road at the flag, as the replay shows it: node tools/road.mjs <race> ... Prints JSON, for scripts/153_official_places.py.
import { readFileSync } from "node:fs";
import { registerHooks } from "node:module";

registerHooks({ resolve: (name, from, next) => next(/^\.\.?\//.test(name) && !/\.\w+$/.test(name) ? `${name}.ts` : name, from) });
const { Replay } = await import("../src/lib/replay.ts");
console.log(JSON.stringify(Object.fromEntries(process.argv.slice(2).map((id) => {
  const f = JSON.parse(readFileSync(`public/data/races/${id}.json`, "utf8")), e = new Replay(f);
  return [id, { cars: e.at(e.end).cars.map((c) => ({ code: c.code, state: c.state, laps: c.lap })), over: Object.fromEntries(f.drivers.map((d) => [d.code, d.laps.end.at(-1) ?? null])), numbers: Object.fromEntries(f.drivers.map((d) => [d.code, d.number])) }];
}))));
