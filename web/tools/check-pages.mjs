// Measures the 35 feature pages side by side on a phone: length of the opening text, where the main chart starts, motion, names for charts, links, tap targets, overflow.
// node tools/check-pages.mjs [race ...]. Needs the preview server. SHOTS=folder saves pictures; WRITE=1 writes results/pages_side_by_side.json.
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", FEATURES = JSON.parse(readFileSync("../configs/features.json", "utf8"));
const races = process.argv.slice(2).length ? process.argv.slice(2) : ["2024-sao-paulo", "2026-miami"], [w, h] = (process.env.SIZE ?? "390x844").split("x").map(Number);
const jobs = races.flatMap((r) => FEATURES.map((f) => [f, r])), rows = [], b = await chromium.launch({ channel: "msedge" });
let k = 0;
await Promise.all([0, 1, 2, 3].map(async () => {
  while (k < jobs.length) {
    const [f, race] = jobs[k++], p = await b.newPage({ viewport: { width: w, height: h }, isMobile: w < 700, hasTouch: w < 700 }), errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    await p.addInitScript(() => {
      window.__moved = new Set(); window.__drawn = 0;
      const ask = window.requestAnimationFrame.bind(window);
      window.requestAnimationFrame = (g) => ask((t) => { window.__drawn++; g(t); });
      setInterval(() => { for (const a of document.getAnimations?.() ?? []) { const e = a.effect?.target; if (e) window.__moved.add(`${a.animationName ?? a.transitionProperty}@${e.className?.baseVal ?? e.className ?? e.tagName}`); } }, 60);
    });
    await p.goto(`${URL}#/${f.path}/${race}`);
    await p.waitForSelector(".trust .next", { timeout: 9000 }).catch(() => errors.push("the end of the page did not come"));
    await p.waitForTimeout(1500);
    if (process.env.SHOTS) await p.screenshot({ path: `${process.env.SHOTS}/${String(f.n).padStart(2, "0")}-${race}.png`, clip: { x: 0, y: 0, width: w, height: h * 2 }, fullPage: true });
    const r = await p.evaluate((h) => {
      const all = (s, r = document) => [...r.querySelectorAll(s)], top = (e) => Math.round(e.getBoundingClientRect().top + scrollY), seen = (e) => { const x = e.getBoundingClientRect(); return x.width > 0 && x.height > 0; };
      const page = document.querySelector(".feature") ?? document.querySelector("main") ?? document.body, lead = page.querySelector(".said") ?? page.querySelector(".lead"), trust = document.querySelector(".trust");
      const big = all("canvas, svg, .axis, table, .bar, ol", page).filter((e) => !e.closest(".race-now, .races, .hm, .plate, .wait, .head") && (() => { const x = e.getBoundingClientRect(); return e.matches(".axis") ? x.width > 60 : x.width > 200 && x.height > 60; })());
      const named = (e) => e.getAttribute("aria-label") || e.getAttribute("aria-labelledby") || e.closest('[aria-hidden="true"], [role="img"][aria-label], button, a');
      return {
        words: lead ? lead.textContent.trim().split(/\s+/).length : 0, lead: lead ? Math.round(lead.getBoundingClientRect().height) : 0, warnings: all(".warned", page).length, chart: big.length ? Math.min(...big.map(top)) : null, what: big[0]?.tagName + "." + (big[0]?.className?.baseVal ?? big[0]?.className),
        long: trust ? top(trust) : null, wide: document.documentElement.scrollWidth > innerWidth, moved: window.__moved.size, drawn: window.__drawn,
        unnamed: all("canvas, svg", page).filter((e) => seen(e) && !named(e)).length + all("button, a", page).filter((e) => seen(e) && !(e.getAttribute("aria-label") || e.textContent.trim())).length,
        small: all("button, a, input, select", page).filter((e) => seen(e) && !e.closest("p") && (e.getBoundingClientRect().height < 24 || e.getBoundingClientRect().width < 24)).length,
        links: all(".next a").length, weak: !!document.querySelector(".trust .weak dd")?.textContent, facts: all(".strip .in > div").length, explain: all(".notes details").length, said: lead?.textContent.trim(),
      };
    }, h);
    rows.push({ n: f.n, name: f.name, race, ...r, errors });
    await p.close();
  }
}));
await b.close();
rows.sort((a, c) => a.race.localeCompare(c.race) || a.n - c.n);
const line = (r) => `${String(r.n).padStart(2)} ${r.name.slice(0, 20).padEnd(20)} w${r.words} chart ${r.chart} end ${r.long} moved ${r.moved}+${r.drawn}${r.unnamed ? ` UNNAMED ${r.unnamed}` : ""}${r.small ? ` small ${r.small}` : ""}${r.wide ? " TOO WIDE" : ""}${r.weak ? "" : " NO WEAKNESS"} ${r.errors.join()}`;
for (const race of races) { console.log(race); const q = rows.filter((r) => r.race === race).map(line); for (let i = 0; i < q.length; i += 2) console.log(q[i].padEnd(76), q[i + 1] ?? ""); }
if (process.env.WRITE) writeFileSync("../results/pages_side_by_side.json", JSON.stringify(rows.map(({ said, what, ...r }) => r), null, 1) + "\n");
if (process.env.TEXT) for (const r of rows) console.log(r.n, r.race, "|", r.said);
