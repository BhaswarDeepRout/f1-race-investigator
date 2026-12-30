/** The three checks of 151_facts_2026.py that need the website's own code: the game, the season what-if and "Ask about a race".
 *  node scripts/151_facts_2026.mjs game|standings|ask <year> <data folder> <file to write> [strategy folder or official table]. Called by the Python script. */
import { readdirSync, readFileSync, writeFileSync } from "node:fs";
import { registerHooks } from "node:module";
import { homedir } from "node:os";
import { join } from "node:path";
import { isMainThread, parentPort, Worker, workerData } from "node:worker_threads";

registerHooks({ resolve: (name, from, next) => next(!from.parentURL?.includes("node_modules") && /^\.\.?\//.test(name) && !/\.\w+$/.test(name) ? `${name}.ts` : name, from) });
const [what, year, folder, to, more] = isMainThread ? process.argv.slice(2) : workerData, root = process.env.F1_PAGES ?? join(import.meta.dirname, ".."), json = (p) => JSON.parse(readFileSync(p, "utf8"));
const plain = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

/** The game drives the plan that was really used, as its page does. `more` is the folder with the strategy files. */
async function game() {
  const S = await import("../web/src/lib/strategy.ts"), P = await import("../web/src/lib/plans.ts"), from = more;
  const race = (file) => {
    const f = json(join(from, file)), at = P.opening(f);
    if (f.mixed || !at) return [];
    return P.finishers(f).map((code) => {
      const c = f.cars[code], r = P.played(f, code, S.realPlan(f, code, at).stops);
      return { race: f.id, code, real: S.finish(f, code, c.end, 0).place, before: S.placeAt(f, code, at, c.end[at - 1]), place: r.real.mid, low: r.real.low, high: r.real.high };
    });
  };
  if (!isMainThread) { parentPort.on("message", (f) => parentPort.postMessage(race(f))); return null; }
  const files = readdirSync(from).filter((f) => f.startsWith(`${year}-`) && f.endsWith(".json")), rows = [];
  await Promise.all(Array.from({ length: 4 }, () => new Promise((done, bad) => {
    const w = new Worker(new URL(import.meta.url), { workerData: process.argv.slice(2) }), go = () => { const f = files.shift(); if (f) w.postMessage(f); else w.terminate().then(done); };
    w.on("error", bad); w.on("message", (r) => { rows.push(...r); go(); }); go();
  })));
  return rows.sort((a, b) => (a.race + a.code < b.race + b.code ? -1 : 1));
}

/** Every place and total of both championships against the FIA's document. The document writes "K. ANTONELLI" and the full names of the entrants. */
async function season() {
  const { realRules, standings, TABLES } = await import("../web/src/lib/standings.ts"), s = json(join(root, "web/public/data/seasons", `${year}.json`)), official = json(more);
  const TEAMS = ["Mercedes", "Ferrari", "Red Bull", "McLaren", "Racing Bulls", "Alpine", "Haas", "Audi", "Williams", "Aston Martin", "Cadillac"], letters = (x) => plain(x).replace(/[^a-z]/g, "");
  const short = (n) => letters(TEAMS.find((x) => n.toLowerCase().includes(x.toLowerCase())) ?? n), named = { drivers: (id) => letters(s.drivers[id].name), teams: (id) => (+year > 2025 ? short(s.teams[id]) : letters(id)) };
  const theirs = { drivers: (n) => letters(n.replace(/^[A-Z]\. /, "")), teams: (n) => (+year > 2025 ? short(n) : letters(n)) };
  const all = (mine, of) => {
    const out = [], n = Math.max(mine.length, official[of].length);
    for (let i = 0; i < n; i++) {
      const a = mine[i], b = official[of][i];
      if (!a || !b || named[of](a.id) !== theirs[of](b[0]) || a.points !== b[1]) out.push({ place: i + 1, mine: a && [named[of](a.id), a.points], official: b });
    }
    return out;
  };
  const simple = (of) => {
    const sum = new Map(), k = of === "drivers" ? 0 : 1;
    for (const r of s.races) for (const c of r.cars) sum.set(c[k], (sum.get(c[k]) ?? 0) + (typeof c[2] === "number" ? TABLES.real[c[2] - 1] ?? 0 : 0));
    return [...sum].map(([id, points]) => ({ id, points })).sort((a, b) => b.points - a.points);
  };
  return { rows: official.drivers.length + official.teams.length, drivers: all(standings(s, realRules(+year), "drivers"), "drivers"), teams: all(standings(s, realRules(+year), "teams"), "teams"),
    simple: all(simple("drivers"), "drivers").length + all(simple("teams"), "teams").length };
}

/** The eight questions of DECISIONS.md for every race of the season in the app. The facts come from Jolpica only. */
async function questions() {
  const { createServer } = await import(`file:///${join(root, "web/node_modules/vite/dist/node/index.js").replaceAll("\\", "/")}`);
  const vite = await createServer({ root: join(root, "web"), server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } });
  const ask = await vite.ssrLoadModule("/src/lib/ask.ts"), pub = (p) => json(join(root, "web/public/data", p)), names = json(join(root, "web/src/lib/last-names.json")), features = json(join(root, "configs/features.json"));
  ask.setRosters(pub("rosters.json"));
  const words = (s) => new Set(plain(s).match(/[a-z]{3,}/g) ?? []), pages = features.filter((f) => f.id).map((f) => [f.id, words(`${f.name} ${f.question}`)]);
  const best = (q) => { const w = words(q), b = pages.map(([id, x]) => [id, [...w].filter((v) => x.has(v)).length]).sort((a, c) => c[1] - a[1])[0]; return b[1] ? b[0] : null; };
  const results = json(join(folder, "reference", `results-${year}.json`)), stops = json(join(folder, "reference", `stops-${year}.json`)), rows = [];
  const secs = (t) => t.split(":").reduce((a, x) => 60 * a + +x, 0), nth = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? "th" : { 1: "st", 2: "nd", 3: "rd" }[n % 10] ?? "th"}`, last = (c) => names[c], has = (say, x) => plain(say).includes(plain(x));
  for (const r of json(join(root, "web/src/lib/races.json")).filter((x) => x.year === +year)) {
    const key = `${r.id.slice(5)}-grand-prix`, cars = results[key].cars, at = (n) => cars.find((c) => c.place === String(n)), winner = at(1), tenth = at(10), chart = json(join(folder, "reference", `laps-${year}-${key}.json`));
    const quick = chart.reduce((a, b) => (secs(b[2]) < secs(a[2]) ? b : a)), made = stops[key].filter(([id]) => id === winner.id).length, race = `${r.place} ${year}`;
    // A car that took the flag, or was laps behind when it fell, did not retire. Neither did one that never started or was disqualified afterwards.
    const out = cars.filter((c) => !/^(Finished|Lapped|\+\d+ Laps?|Did not start|Disqualified|Withdrew|Did not qualify)$/i.test(c.status));
    const count = (say) => +(say.match(/made (\d+|no|one) pit stops?/)?.[1].replace("no", "0").replace("one", "1") ?? NaN);
    const list = [
      ["winner", `Who won ${race}?`, (s) => has(s, `${last(winner.code)} won`)],
      ["podium", `Who was on the podium at ${race}?`, (s) => { const p = [1, 2, 3].map((n) => plain(s).indexOf(plain(last(at(n).code)))); return p[0] >= 0 && p[0] < p[1] && p[1] < p[2]; }],
      ["grid", `Where did ${last(winner.code)} start at ${race}?`, (s) => (winner.grid === "0" ? has(s, "pit lane") : has(s, `started ${nth(+winner.grid)} `) || has(s, `started ${nth(+winner.grid)}.`))],
      ["place", `Where did ${last(tenth.code)} finish at ${race}?`, (s) => has(s, "finished 10th")],
      ["stops", `How many stops did ${last(winner.code)} make at ${race}?`, (s) => count(s) === made],
      ["fastest", `Who set the fastest lap at ${race}?`, (s) => has(s, `${last(quick[0])} drove the fastest lap`)],
      ["laps", `How many laps did ${race} have?`, (s) => has(s, `had ${Math.max(...cars.map((c) => +c.laps))} laps`)],
      ["retired", `Who retired at ${race}?`, (s) => { const said = s.split(/stopped before the end/)[0]; return cars.every((c) => has(said, last(c.code)) === out.includes(c)) || (!out.length && /nobody|every/i.test(s)); }],
    ];
    for (const [kind, q, right] of list) {
      const p = ask.understand(q, r.id), a = p.kind ? ask.answer(p, pub(`races/${p.race}-report.json`), ask.files(p).length ? pub(ask.files(p)[0]) : null) : null;
      rows.push({ race: r.id, kind, q, result: !p.kind ? "cannot" : p.race === r.id && right(a.say) ? "right" : "wrong", said: a?.say ?? p.why, baseline: best(q) === ask.pageOf(kind),
        fact: { winner: winner.code, podium: [1, 2, 3].map((n) => at(n).code).join(" "), grid: winner.grid, place: tenth.code, stops: made, fastest: quick[0], laps: Math.max(...cars.map((c) => +c.laps)), retired: out.map((c) => c.code).join(" ") }[kind] });
    }
  }
  await vite.close();
  return rows;
}

const out = await { game, standings: season, ask: questions }[what]();
if (isMainThread) { writeFileSync(to, JSON.stringify(out)); if (what === "ask") process.exit(0); }
