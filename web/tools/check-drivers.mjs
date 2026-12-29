// A group page is about one driver: node tools/check-drivers.mjs [race ...]. Opens every group for every race, for a visitor who has chosen nobody and for some who have, and compares the names on the page. Needs `npm run preview -- --port 4173`.
import { pathToFileURL } from "node:url";
import { chromium } from "playwright-core";
import { readFileSync } from "node:fs";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", GROUPS = ["incidents", "drivers", "constructors", "races"];
const homes = JSON.parse(readFileSync("public/data/rosters.json", "utf8")), LAST = JSON.parse(readFileSync("src/lib/last-names.json", "utf8")), GRID = JSON.parse(readFileSync("src/lib/grid.json", "utf8"));

/** Runs in the page: whom the opening feature shows as chosen, read from its lists, buttons and big names, and whom the questions ask about. */
function read({ codes, names, plates }) {
  const one = (t) => { const s = t.trim(); return codes.find((c, i) => new RegExp(`^(\\d+\\s*)?(${c}|${names[i]})\\b`).test(s)); };
  const box = document.querySelector(".opens"), shown = new Set(), teams = new Set();
  for (const e of box.querySelectorAll("select")) { const c = one(e.selectedOptions[0]?.textContent ?? ""); if (c && e.selectedIndex >= 0 && !/^now|then/.test(e.value)) { shown.add(c); break; } }
  for (const e of box.querySelectorAll('[aria-pressed="true"], .duo b')) {
    codes.forEach((c, i) => { if (new RegExp(`(^|[^\\p{L}])(${c}|${names[i]})([^\\p{L}]|$)`, "u").test(e.innerText)) shown.add(c); });
    for (const [t, list] of plates) if (new RegExp(`\\b${t}\\b`).test(e.innerText)) list.forEach((x) => teams.add(x));
  }
  const s = document.querySelector(".asks select");
  return { shown: [...shown], teams: [...teams], asked: s?.value, options: s ? s.options.length : 0, questions: [...document.querySelectorAll(".asks li")].map((l) => l.innerText).join(" "), title: box.querySelector(".title")?.innerText };
}

export async function drivers(races, visitors = [null, "HAM", "STR", "LAW"]) {
  const browser = await chromium.launch({ channel: "msedge" }), bad = [], seen = [], todo = races.flatMap((r) => GROUPS.flatMap((g) => visitors.map((v) => [r, g, v])));
  await Promise.all(Array.from({ length: 6 }, async () => {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 900 }, reducedMotion: "reduce" });
    for (let job = todo.shift(); job; job = todo.shift()) {
      const [race, group, visitor] = job, home = homes.find((h) => h.id === race), page = await ctx.newPage(), codes = Object.keys(home.teams), at = `${group} ${race}, ${visitor ?? "nobody chosen"}`;
      try {
        page.on("pageerror", (e) => bad.push(`${at}: ${e.message}`));
        await page.addInitScript((v) => { localStorage.clear(); if (v) localStorage.setItem("driver", v); }, visitor);
        await page.goto(`${URL}#/${group}/${race}`);
        await page.waitForSelector(".opens .feature .title");
        await page.waitForSelector(".asks select");
        await page.waitForTimeout(450);
        const names = codes.map((c) => LAST[c] ?? c), year = GRID[home.year]?.teams ?? GRID.teams?.[home.year] ?? {};
        const plates = Object.values(home.teams).filter((t, i, l) => l.indexOf(t) === i).map((t) => [year[t]?.code ?? t, codes.filter((c) => home.teams[c] === t)]);
        const r = await page.evaluate(read, { codes, names, plates });
        if (!codes.includes(r.asked)) bad.push(`${at}: asks about ${r.asked}`);
        const all = r.shown.length ? r.shown : r.teams; // a team page shows no driver of its own
        if (all.length && !all.includes(r.asked)) bad.push(`${at}: "${r.title}" shows ${[...new Set(all)].join(", ")}, and the questions ask about ${r.asked}`);
        for (const c of codes) if (c !== r.asked && new RegExp(`\\b${names[codes.indexOf(c)]}\\b`).test(r.questions)) bad.push(`${at}: a question names ${c}, not ${r.asked}`);
        seen.push([at, r.title, [...new Set(all)].join("/") || "no choice", r.asked]);
      } catch (e) { bad.push(`${at}: ${e.message.split("\n")[0]}`); }
      await page.close();
    }
    await ctx.close();
  }));
  await browser.close();
  return { bad: bad.sort(), seen: seen.sort((a, b) => a[0].localeCompare(b[0])) };
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const only = process.argv.slice(2), { bad, seen } = await drivers(only.length ? only : homes.map((h) => h.id));
  if (process.env.SHOW) for (const s of seen) console.log(s.join(" | "));
  console.log(bad.length ? bad.join("\n") : `One driver on each of ${seen.length} group pages.`);
  process.exitCode = bad.length ? 1 : 0;
}
