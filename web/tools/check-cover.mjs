// No picture may cover text, on any page, at the widths where the layout is tightest: node tools/check-cover.mjs [width ...]. Needs `npm run preview -- --port 4173`.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", RACES = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];
const hashes = ["", "#/how-well", ...["incidents", "drivers", "constructors", "races"].flatMap((g) => RACES.map((r) => `#/${g}/${r}`)), ...RACES.map((r) => `#/replay/${r}`), ...JSON.parse(readFileSync("../configs/features.json", "utf8")).filter((f) => f.path && f.path !== "replay").flatMap((f) => RACES.map((r) => `#/${f.path}/${r}`))];

/** Runs in the page: every visible line of text against every visible picture that does not hold it. */
function covered() {
  const page0 = scrollY, bad = [], lines = [], seen = (e) => e.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  // What is left of a box after every list that scrolls or cuts off has cut it.
  const cut = (e, r) => {
    let b = { left: r.left, right: r.right, top: r.top, bottom: r.bottom };
    for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflow !== "visible") { const c = p.getBoundingClientRect(); b = { left: Math.max(b.left, c.left), right: Math.min(b.right, c.right), top: Math.max(b.top, c.top), bottom: Math.min(b.bottom, c.bottom) }; }
    return b.right - b.left > 2 && b.bottom - b.top > 3 ? b : null;
  };
  const stays = (e) => { for (let p = e; p; p = p.parentElement) if (/fixed|sticky/.test(getComputedStyle(p).position)) return true; return false; };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    const own = t.parentElement;
    if (!t.data.trim() || own.closest("svg, canvas, script, style, option, .hide, .links, .bar") || !seen(own)) continue; // the two bars lie over the page on purpose, on a background of their own
    const range = document.createRange();
    range.selectNodeContents(t);
    for (const q of range.getClientRects()) { const r = cut(own, q); if (r) lines.push({ own, r, say: t.data.trim().slice(0, 50) }); }
  }
  // Helmets and drawn marks may not touch text at all, in front of it or behind it.
  const art = [...document.querySelectorAll(".hm, .mark, img")].filter(seen).map((e) => ({ e, r: cut(e, e.getBoundingClientRect()) })).filter((x) => x.r);
  for (const { own, r, say } of lines) for (const { e, r: q } of art) {
    const w = Math.min(r.right, q.right) - Math.max(r.left, q.left), h = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
    if (w > 2 && h > 3 && !e.contains(own)) bad.push(`"${say}" and ${e.className.baseVal ?? e.className}, ${Math.round(w)}x${Math.round(h)} px`);
  }
  // Charts and maps may lie behind text, but nothing drawn may lie on top of it. A picture that lets the pointer through would hide from elementsFromPoint.
  const style = document.head.appendChild(Object.assign(document.createElement("style"), { textContent: "* { pointer-events: auto !important; }" }));
  for (const { own, r, say } of lines) {
    if (stays(own)) continue; // it would move with the scrolling below
    scrollTo({ top: r.top + page0 - innerHeight / 2, behavior: "instant" });
    const y = (r.top + r.bottom) / 2 + page0 - scrollY;
    hit: for (const f of [0.1, 0.3, 0.5, 0.7, 0.9]) for (const e of document.elementsFromPoint(r.left + (r.right - r.left) * f, y)) {
      if (e === own || own.contains(e)) break;
      if (e.tagName === "CANVAS") {
        const b = e.getBoundingClientRect(), k = e.width / b.width, x = r.left + (r.right - r.left) * f;
        if (!e.width || !e.getContext("2d")?.getImageData(Math.floor((x - b.left) * k), Math.floor((y - b.top) * k), 1, 1).data[3]) continue;
      } else if (!e.closest("svg") || e.tagName === "svg") continue;
      bad.push(`"${say}" under a drawing in ${e.tagName} ${e.closest("canvas, svg").getAttribute("class") ?? ""}`);
      break hit;
    }
  }
  style.remove();
  return [...new Set(bad)];
}

/** One line for each page and width where a picture covers text. */
export async function cover(widths, only = "") {
  const browser = await chromium.launch({ channel: "msedge" }), todo = widths.flatMap((w) => hashes.filter((h) => h.includes(only)).map((h) => [w, h])), found = [];
  await Promise.all(Array.from({ length: 8 }, async () => {
    for (let job = todo.shift(); job; job = todo.shift()) {
      const [width, hash] = job, page = await (await browser.newContext({ viewport: { width, height: 900 }, reducedMotion: "reduce" })).newPage();
      try {
        await page.goto(URL + hash);
        await page.waitForSelector(hash.startsWith("#/replay") ? ".map .now" : hash === "#/how-well" ? ".checks-table tbody tr" : /^#\/\w+\/\d/.test(hash) ? ".asks .hm" : hash ? ".trust" : ".four .vs");
        await page.waitForTimeout(400);
        const bad = await page.evaluate(covered);
        if (bad.length) found.push(`${width} px ${hash || "home"}: ${bad.slice(0, 5).join("; ")}`);
      } catch (e) { found.push(`${width} px ${hash || "home"}: ${e.message.split("\n")[0]}`); }
      await page.context().close();
    }
  }));
  await browser.close();
  return found.sort();
}
if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  const given = process.argv.slice(2).map(Number).filter(Boolean), widths = given.length ? given : [820, 1040], bad = await cover(widths, process.env.ONLY);
  console.log(bad.length ? bad.join("\n") : `No picture covers text on ${hashes.length} pages at ${widths.join(", ")} px.`);
  process.exitCode = bad.length ? 1 : 0;
}
