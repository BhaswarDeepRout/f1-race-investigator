// Can everyone use it? node tools/check-access.mjs [race ...]. For every page: contrast of all texts, names of controls, charts and maps, headings, a visible focus on every control that Tab reaches, nothing that moves with motion off,
// and text at 200% on a phone without anything cut off. Needs `npm run preview -- --port 4173`. ONLY=<text> takes some pages, WIDTH another width.
import { readFileSync } from "node:fs";
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", list = JSON.parse(readFileSync("src/lib/features.json", "utf8")), races = process.argv.slice(2).length ? process.argv.slice(2) : ["2026-miami"], width = Number(process.env.WIDTH ?? 390);
const pages = races.flatMap((r) => ["", "how-well", "nothing-here", "incidents/", "drivers/", "constructors/", "races/", ...Object.entries(list).map(([id, f]) => `${id === "replay" ? "replay" : f.path}/`)].map((p) => (p.endsWith("/") ? p + r : p))).filter((p) => p.includes(process.env.ONLY ?? ""));
const look = () => {
  const bad = new Set(), rgb = (s) => { const m = s.match(/[\d.]+/g)?.map(Number) ?? [0, 0, 0, 0]; return s.startsWith("color(") ? [m[0] * 255, m[1] * 255, m[2] * 255, m[3] ?? 1] : [m[0], m[1], m[2], m[3] ?? 1]; };
  const lum = (c) => { const [r, g, b] = c.map((v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
  const over = (a, b) => [0, 1, 2].map((i) => a[i] * a[3] + b[i] * (1 - a[3]));
  const back = (e) => { const all = []; for (let x = e; x; x = x.parentElement) { const s = getComputedStyle(x); if (s.backgroundImage.includes("url")) return null; const c = rgb(s.backgroundColor); if (c[3]) all.push(c); if (c[3] === 1) break; } return all.reverse().reduce((b, c) => over(c, b), [10, 10, 11]); };
  const seen = (e) => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 1 && r.height > 1 && s.visibility !== "hidden" && !e.closest(".hide, .skip, [aria-hidden='true']"); };
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    const e = t.parentElement;
    if (!t.textContent.trim() || !seen(e) || e.closest("svg, option, script, :disabled")) continue;
    const s = getComputedStyle(e), b = back(e);
    if (!b) continue;
    let o = 1; for (let x = e; x; x = x.parentElement) o *= Number(getComputedStyle(x).opacity);
    const c = rgb(s.color), f = over([c[0], c[1], c[2], c[3] * o], b), [hi, lo] = [lum(f), lum(b)].sort((x, y) => y - x), size = parseFloat(s.fontSize), need = size >= 24 || (size >= 18.6 && Number(s.fontWeight) >= 700) ? 3 : 4.5, ratio = (hi + 0.05) / (lo + 0.05);
    if (ratio < need - 0.01) bad.add(`contrast ${ratio.toFixed(1)} of ${need}: "${t.textContent.trim().slice(0, 30)}" ${e.tagName}.${e.className}`);
    if (size < 12) bad.add(`text of ${size} px: "${t.textContent.trim().slice(0, 20)}"`);
  }
  const name = (e) => (e.getAttribute("aria-label") ?? "") + (e.getAttribute("aria-labelledby") ? "x" : "") + (e.closest("label")?.textContent ?? "") + (e.tagName === "CANVAS" || e.tagName === "svg" ? (e.querySelector("title")?.textContent ?? "") : e.textContent) + (e.title ?? "");
  for (const e of document.querySelectorAll("a, button, input, select, canvas, summary, [role=img], [role=slider], [tabindex='0']")) if (!e.closest("[aria-hidden='true']") && !name(e).trim()) bad.add(`no name: ${e.tagName}.${e.className}`);
  for (const e of document.querySelectorAll("main svg")) if (!e.closest("[aria-hidden='true']") && !e.getAttribute("aria-label") && !e.closest("button, a")) bad.add(`svg without name: ${e.getAttribute("class")}`);
  const h = [...document.querySelectorAll("h1, h2, h3, h4")].filter(seen).map((e) => Number(e.tagName[1]));
  if (h.filter((n) => n === 1).length !== 1) bad.add(`${h.filter((n) => n === 1).length} main headings`);
  h.forEach((n, i) => i && n - h[i - 1] > 1 && bad.add(`a heading jumps from ${h[i - 1]} to ${n}`));
  const ids = [...document.querySelectorAll("[id]")].map((e) => e.id); if (new Set(ids).size !== ids.length) bad.add("an id is there twice");
  return [...bad];
};
const browser = await chromium.launch({ channel: "msedge" }), found = {};
await Promise.all(Array.from({ length: 4 }, async () => {
  for (let u = pages.shift(); u !== undefined; u = pages.shift()) {
    const bad = (found[u || "home"] = []);
    const ctx = await browser.newContext({ viewport: { width, height: 844 }, isMobile: width < 701, hasTouch: width < 701, reducedMotion: "reduce" }), p = await ctx.newPage();
    p.on("pageerror", (e) => bad.push(e.message));
    await p.goto(URL + (u && `#/${u}`));
    await p.waitForSelector("h1"); await p.waitForTimeout(1300);
    bad.push(...await p.evaluate(look));
    const moving = await p.evaluate(() => document.getAnimations().filter((a) => a.playState === "running" && Number(a.effect.getTiming().duration) > 1).map((a) => `moves with motion off: ${a.animationName ?? a.transitionProperty} ${a.effect.target?.className}`).concat(document.querySelector("[data-wait]") ? ["something waits with motion off"] : []));
    bad.push(...new Set(moving));
    const tabs = await p.evaluate(() => [...document.querySelectorAll("a[href], button:not(:disabled), input, select, summary, [tabindex='0']")].filter((e) => e.checkVisibility()).length);
    for (let i = 0; i < Math.min(tabs, 45); i++) {
      await p.keyboard.press("Tab");
      const b = await p.evaluate(() => { const e = document.activeElement; if (!e || e === document.body) return null; const s = getComputedStyle(e), r = e.getBoundingClientRect(); return (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2) || s.boxShadow.includes("0px 0px 0px 3px") ? (r.bottom < 0 || r.top > innerHeight ? `focus out of sight: ${e.tagName}.${e.className}` : null) : `no visible focus: ${e.tagName}.${e.className} ${e.type ?? ""}`; });
      if (b) bad.push(b);
    }
    // Android and iPhones enlarge the text and leave the layout as it is.
    await p.addStyleTag({ content: "html { -webkit-text-size-adjust: 200% !important; text-size-adjust: 200% !important; }" });
    const big = await p.evaluate(() => { const all = [...document.querySelectorAll("body *")].filter((e) => !e.closest("svg, canvas") && e.childNodes.length && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())), was = all.map((e) => parseFloat(getComputedStyle(e).fontSize)); return { all: all.length, first: was[0] }; });
    await p.evaluate(() => { const all = [...document.querySelectorAll("body *")].filter((e) => !e.closest("svg, canvas") && [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())), size = all.map((e) => parseFloat(getComputedStyle(e).fontSize)); all.forEach((e, i) => { if (size[i] <= 24) e.style.fontSize = `${size[i] * 2}px`; }); });
    await p.waitForTimeout(250);
    if (big.all) bad.push(...await p.evaluate(() => {
      const out = new Set();
      if (document.documentElement.scrollWidth > innerWidth + 2) { const e = [...document.querySelectorAll("main *")].find((x) => x.getBoundingClientRect().right > innerWidth + 2 && !x.closest(".zoom, .rail, .list, svg, .races")); out.add(`200%: page ${document.documentElement.scrollWidth} px wide ${e?.tagName}.${e?.className}`); }
      for (const e of document.querySelectorAll("main *")) { const s = getComputedStyle(e); if ((s.overflowY === "hidden" || s.overflowY === "clip") && s.textOverflow !== "ellipsis" && e.scrollHeight > e.clientHeight + 6 && !e.matches(".banner") && e.clientHeight && e.textContent.trim() && !e.closest(".hide, svg, .feed, .stints, [role=text]")) out.add(`200%: cut off ${e.tagName}.${e.className}`); }
      // Words wider than their button or link, and words of the menu that lie on each other.
      for (const e of document.querySelectorAll(".b, .race-now, .links a")) if (e.checkVisibility() && e.clientWidth && (e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 6)) out.add(`200%: words leave ${e.tagName}.${e.className} "${e.textContent.trim().slice(0, 20)}"`);
      const menu = [...document.querySelectorAll(".links a")].filter((e) => e.checkVisibility()).map((e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect(); });
      menu.forEach((r, i) => { if (i && Math.abs(r.top - menu[i - 1].top) < 4 && r.left < menu[i - 1].right) out.add("200%: words of the menu overlap"); });
      return [...out];
    }));
    await ctx.close();
  }
}));
await browser.close();
const all = {};
for (const [p, l] of Object.entries(found)) for (const x of new Set(l)) (all[x] ??= []).push(p);
for (const [x, p] of Object.entries(all).sort((a, b) => b[1].length - a[1].length)) console.log(`${p.length}× ${x}   ${p.slice(0, 3).join(" ")}`);
console.log(`${Object.keys(found).length} pages, ${Object.keys(all).length} different problems`);
