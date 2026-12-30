// The fourth data check of a race: node tools/check-races.mjs [race ...]. Opens the home page, the four groups and all 35 features for each race and looks for errors, empty values and half-filled sentences. WIDTH=390 takes a phone. SHOTS=<folder> keeps a picture of every page. Needs `npm run preview -- --port 4173`.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", read = (f) => JSON.parse(readFileSync(f, "utf8"));
const FEATURES = read("../configs/features.json").filter((f) => f.path).map((f) => f.path), GROUPS = ["incidents", "drivers", "constructors", "races"], WIDTH = Number(process.env.WIDTH ?? 1280);
const HALF = [/undefined|\bNaN\b|\bnull\b|Infinity|\[object/, /\{\w+\}/, /\(\s*\)/, /\s[,;](\s|$)/, /[a-z]\s\.(\s|$)/, /\b(of|for|by|than|and|or|the|a|an|to|with|in|at|from)[.,?!:](\s|$)(?!\d)/, /,\s*,|\.\.(?!\.)/, /\b0 of 0\b/, /[−-]0(\.0+)?\s?(s|km|%)/, /(?<![\d.,] ?|and )\b1 (laps|races|cars|drivers|times|places|stops|corners|points|seconds)\b/, /\b([a-z]{2,}) \1\b(?<!that that|had had|RB RB|race race|\bof the race race\b)/i];
/** Sentences that end in a preposition on purpose. */
const FINE = /what (it|this|that|they)[^.?]* (of|for|to|with|from|in|at)|to compare with|look(ed|s)? (at|for)|drive(n|s)? (at|in|to)|stand(s)? (for|in)|which [^.?]* (of|for|to|with|from|in|at|by)|the one[^.?]* (in|on|at)|came from|comes from|to begin with|nobody to|lucky with|choose from|someone by|one by|get past|gets by|a car by|note and|expected order with/i;
const NAMES = Object.fromEntries(read("src/lib/races.json").map((r) => [r.id, r.name]));

function text() {
  const root = document.querySelector("main") ?? document.body, out = [];
  for (const e of root.querySelectorAll("p, h1, h2, h3, li, td, th, dd, dt, figcaption, summary, label, [aria-label]")) {
    if (e.closest("details:not([open])") === null || e.tagName === "SUMMARY") { const s = e.innerText?.replace(/\s+/g, " ").trim(); if (s && s.length < 900) out.push(s); }
    const a = e.getAttribute("aria-label"); if (a) out.push(a);
  }
  return [...new Set(out)];
}

export async function races(ids, only = "") {
  const browser = await chromium.launch({ channel: "msedge" }), bad = {}, todo = ids.flatMap((r) => ["", ...GROUPS.map((g) => `${g}/${r}`), ...FEATURES.map((f) => `${f}/${r}`)].filter((p) => p.includes(only)).map((p) => [r, p])), shots = process.env.SHOTS, all = todo.length;
  if (shots) mkdirSync(shots, { recursive: true });
  await Promise.all(Array.from({ length: 6 }, async () => {
    const ctx = await browser.newContext({ viewport: { width: WIDTH, height: WIDTH < 700 ? 844 : WIDTH < 1000 ? 1100 : 860 }, reducedMotion: "reduce", ...(WIDTH < 1000 ? { isMobile: true, hasTouch: true } : {}) });
    for (let job = todo.shift(); job; job = todo.shift()) {
      const [race, path] = job, page = await ctx.newPage(), say = (m) => (bad[race] ??= []).push(`${path || "home"}: ${m}`);
      page.on("pageerror", (e) => say(e.message));
      page.on("console", (m) => m.type() === "error" && say(m.text().slice(0, 200)));
      page.on("response", (r) => r.status() >= 400 && say(`${r.status()} ${r.url().split("/").slice(-2).join("/")}`));
      await page.addInitScript((r) => { localStorage.clear(); localStorage.setItem("race", r); }, race);
      try {
        await page.goto(`${URL}#/${path}`);
        await page.waitForSelector(path.startsWith("replay") ? ".map .now" : !path ? ".four .stops" : /^\w+\/\d/.test(path) ? ".asks .hm" : ".trust", { timeout: 20000 });
        await page.waitForTimeout(350);
        await page.waitForFunction(() => !document.querySelector(".wait"), null, { timeout: 10000 }).catch(() => {}); // over the internet the data takes longer
        await page.evaluate(() => document.querySelectorAll("details").forEach((d) => { d.open = true; }));
        for (const s of await page.evaluate(text)) for (const h of HALF) { const m = h.exec(s); if (m && !(h === HALF[5] && FINE.test(s))) say(`"${s.slice(Math.max(0, m.index - 60), m.index + 50)}"`); }
        if (await page.locator(".wait").count()) say("still loading");
        const shown = path.startsWith("season") ? NAMES[race] : (await page.locator(".race-now b").first().textContent({ timeout: 3000 }).catch(() => "no race"));
        if (!NAMES[race] || shown !== NAMES[race]) say(`shows ${shown}, not ${NAMES[race] ?? "a race of the app"}`);
        const over = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
        if (over > 0) say(`${over} px too wide at ${WIDTH}`);
        if (shots) { await page.evaluate(() => document.querySelectorAll("details").forEach((d) => { d.open = false; })); await page.screenshot({ path: `${shots}/${race}-${path.replace(/\W+/g, "-") || "home"}.png`.replace(`-${race}.png`, ".png"), fullPage: !path }); }
      } catch (e) { say(e.message.split("\n")[0]); }
      await page.close();
    }
    await ctx.close();
  }));
  await browser.close();
  return { bad: Object.fromEntries(Object.entries(bad).map(([k, v]) => [k, [...new Set(v)].sort()])), pages: all };
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const ids = process.argv.slice(2).length ? process.argv.slice(2) : read("src/lib/races.json").map((r) => r.id), { bad, pages } = await races(ids, process.env.ONLY);
  for (const [r, list] of Object.entries(bad)) console.log(`${r}\n  ${list.join("\n  ")}`);
  console.log(`${pages} pages of ${ids.length} races, ${Object.keys(bad).length ? `something wrong in ${Object.keys(bad).length}` : "nothing wrong"}.`);
  if (process.env.WRITE) { const file = "../results/site_races.json", all = read(file); for (const id of ids) if (all.races[id]) { all.races[id].pages = { opened: pages / ids.length, wrong: bad[id] ?? [] }; all.races[id].passed.pages = !bad[id]; } writeFileSync(file, `${JSON.stringify(all, null, 1)}\n`); }
  process.exitCode = Object.keys(bad).length ? 1 : 0;
}
