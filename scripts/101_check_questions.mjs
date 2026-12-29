/** The check of "Ask about a race": the 60 questions of configs/questions.json, which were committed before the matching was built.
 *  node scripts/101_check_questions.mjs          writes results/ask_check.json. The very first run is also kept in results/ask_first.json and never written again. */
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { createServer } from "../web/node_modules/vite/dist/node/index.js";

const root = join(import.meta.dirname, ".."), read = (p) => JSON.parse(readFileSync(join(root, p), "utf8")), data = (p) => read(`web/public/data/${p}`);
const vite = await createServer({ root: join(root, "web"), server: { middlewareMode: true, hmr: false, ws: false }, appType: "custom", logLevel: "error", optimizeDeps: { noDiscovery: true } });
const ask = await vite.ssrLoadModule("/src/lib/ask.ts"), features = read("configs/features.json");
ask.setRosters(data("rosters.json"));
ask.setRaces(ask.askRaces().filter((r) => ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].includes(r.id))); // the races of the app when the questions were written

const plain = (s) => s.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase(), wordsOf = (s) => new Set(plain(s).match(/[a-z]{3,}/g) ?? []);
const pages = features.filter((f) => f.id).map((f) => [f.id, wordsOf(`${f.name} ${f.question}`)]);
/** The page whose name and question share the most words with the question. */
const baseline = (q) => { const w = wordsOf(q), best = pages.map(([id, x]) => [id, [...w].filter((v) => x.has(v)).length]).sort((a, b) => b[1] - a[1])[0]; return best[1] ? best[0] : null; };

const rows = read("configs/questions.json").questions.map((t) => {
  const p = ask.understand(t.q, t.open), a = p.kind ? ask.answer(p, data(`races/${p.race}-report.json`), ask.files(p).length ? data(ask.files(p)[0]) : null) : null, simple = baseline(t.q);
  const right = t.can ? !!p.kind && p.kind === t.kind && p.race === t.race && (!t.who || p.who === t.who) && t.holds.every((h) => plain(a.say).includes(plain(h))) : !p.kind;
  return { q: t.q, can: t.can, race: t.can ? t.race : t.open, result: right ? "right" : p.kind ? "wrong" : "cannot", got: p.kind ? { ...p, page: a.page, say: a.say } : p.why, baseline: t.can ? simple === ask.pageOf(t.kind) : simple === null };
});
await vite.close();
const n = (f) => rows.filter(f).length, races = ask.askRaces().map((r) => r.id);
const out = {
  questions: rows.length, can: n((r) => r.can), right: n((r) => r.can && r.result === "right"), wrong: n((r) => r.can && r.result === "wrong"), refused: n((r) => r.can && r.result === "cannot"),
  cannot: n((r) => !r.can), cannot_right: n((r) => !r.can && r.result === "right"), cannot_wrong: n((r) => !r.can && r.result === "wrong"),
  baseline_right: n((r) => r.can && r.baseline), baseline_cannot_right: n((r) => !r.can && r.baseline), kinds: ask.KIND_COUNT,
  app: Object.fromEntries(races.map((id) => [id, { questions: n((r) => r.can && r.race === id), right: n((r) => r.can && r.race === id && r.result === "right"), wrong: n((r) => r.can && r.race === id && r.result === "wrong") }])),
  rows,
};
const text = JSON.stringify(out, null, 1) + "\n", first = join(root, "results/ask_first.json");
if (!existsSync(first)) writeFileSync(first, text);
writeFileSync(join(root, "results/ask_check.json"), text);
console.log(JSON.stringify({ ...out, rows: undefined }));
for (const r of rows) if (r.result !== "right") console.log(r.result, "|", r.q, "|", JSON.stringify(r.got).slice(0, 400));
