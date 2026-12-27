/** The check of the season what-if: with the real rules, the code of the page must give the FIA's final standings of 2018 to 2025 exactly. Writes results/standings_check.json.
 *  node scripts/97_check_standings.mjs [folder with F1DB's standings after every race] */
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { realRules, standings, TABLES } from "../web/src/lib/standings.ts";

const root = join(import.meta.dirname, ".."), read = (p) => JSON.parse(readFileSync(join(root, p), "utf8")), official = read("configs/official_standings.json").seasons;
const plain = (s) => s.normalize("NFKD").replace(/[^A-Za-z]/g, "").toUpperCase();
/** Everything that differs from the FIA's document: place or points of anyone. */
export function differences(mine, theirs, name) {
  const out = [], n = Math.max(mine.length, theirs.length);
  for (let i = 0; i < n; i++) {
    const a = mine[i], [who, points] = theirs[i] ?? [];
    if (!a || !who || plain(name(a.id)) !== plain(who) || a.points !== points) out.push({ place: i + 1, mine: a && [name(a.id), a.points], official: [who, points] });
  }
  return out;
}
const simple = (s, of) => {
  const all = new Map(), k = of === "drivers" ? 0 : 1;
  for (const r of s.races) for (const c of r.cars) all.set(c[k], (all.get(c[k]) ?? 0) + (typeof c[2] === "number" ? TABLES.real[c[2] - 1] ?? 0 : 0));
  return [...all].map(([id, points]) => ({ id, points })).sort((a, b) => b.points - a.points);
};
if (process.argv[1] === import.meta.filename) {
  const out = { seasons: {}, wrong: 0, rows: 0, baseline_wrong: 0, races: 0, races_wrong: [] };
  for (const [year, o] of Object.entries(official)) {
    const s = read(`web/public/data/seasons/${year}.json`), names = { drivers: (id) => s.drivers[id].name, teams: (id) => id }, one = {};
    for (const of of ["drivers", "teams"]) {
      const d = differences(standings(s, realRules(s.year), of), o[of], names[of]), b = differences(simple(s, of), o[of], names[of]);
      one[of] = { rows: o[of].length, wrong: d, baseline_wrong: b.length };
      out.wrong += d.length; out.rows += o[of].length; out.baseline_wrong += b.length;
    }
    out.seasons[year] = one;
    const folder = join(process.argv[2] ?? join(homedir(), "f1data", "f1db"), "src/data/seasons", year, "races");
    if (existsSync(folder)) for (const [i, race] of readdirSync(folder).sort().entries()) for (const [of, file, key] of [["drivers", "driver-standings.yml", "driverId"], ["teams", "constructor-standings.yml", "constructorId"]]) {
      const text = readFileSync(join(folder, race, file), "utf8"), theirs = new Map([...text.matchAll(new RegExp(`${key}: (\\S+)[\\s\\S]*?points: ([\\d.]+)`, "g"))].map((m) => [m[1], +m[2]]));
      const mine = new Map(standings(s, realRules(s.year), of, i + 1).map((r) => [r.id.replace("racing-point-force-india", "force-india"), r.points]));
      const bad = [...theirs].filter(([id, p]) => (mine.get(id) ?? 0) !== p).map(([id, p]) => [id, mine.get(id) ?? 0, p]);
      out.races++; if (bad.length) out.races_wrong.push({ year: +year, race, of, bad });
    }
  }
  writeFileSync(join(root, "results/standings_check.json"), JSON.stringify(out, null, 1) + "\n");
  console.log("rows", out.rows, "wrong", out.wrong, "baseline wrong", out.baseline_wrong, "| tables after each race", out.races, "wrong", out.races_wrong.length);
  for (const [y, s] of Object.entries(out.seasons)) for (const of of ["drivers", "teams"]) if (s[of].wrong.length) console.log(y, of, JSON.stringify(s[of].wrong));
  console.log(JSON.stringify(out.races_wrong).slice(0, 3000));
}
