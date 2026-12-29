// Loading on a slow connection: node tools/measure-loading.mjs [times]. Phone size, 1.6 Mbit/s, 150 ms delay, a processor 4 times slower, nothing cached. Each page is opened three times and the middle value counts.
// Also says where the time goes. SITE=<address> measures another build, WRITE=1 saves it in results/site_checks.json, ONLY=<text> takes some pages. Needs `npm run preview -- --port 4173`, a cool computer and its charger.
import { readFileSync, writeFileSync } from "node:fs";
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", TIMES = Number(process.argv[2] ?? 3), AT_ONCE = 3;
const read = (f) => JSON.parse(readFileSync(f, "utf8")), phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };
const RACE = { incidents: "2025-monaco", drivers: "2025-monaco", constructors: "2025-abu-dhabi", races: "2024-sao-paulo" }, EMPTY = { "races/safety": "2024-sao-paulo", "races/forecast": "2025-abu-dhabi", "races/what-if": "2025-abu-dhabi", "races/strategist": "2025-abu-dhabi", "races/overtake": "2025-abu-dhabi" };
const PAGES = ["", "how-well", ...Object.keys(RACE).map((g) => `${g}/${RACE[g]}`), ...read("../configs/features.json").filter((f) => f.path).map((f) => `${f.path}/${EMPTY[f.path] ?? RACE[f.path.split("/")[0]] ?? RACE.races}`)].filter((p) => p.includes(process.env.ONLY ?? ""));
/** The page can be used: its table, list, form or chart is there, or its circuit is drawn. */
const ready = () => {
  if (document.querySelector(".checks-table tbody tr, .paces li, .feature .stints, .feature .graph, .feature .morph path, .lane li, .feature form input")) return true;
  const c = document.querySelector("canvas");
  if (!c || !c.width) return false;
  const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
  for (let i = 3; i < d.length; i += 4 * 97) if (d[i] > 200) return true;
  return false;
};
const browser = await chromium.launch({ channel: "msedge" }), middle = (l) => [...l].sort((a, b) => a - b)[Math.floor(l.length / 2)], all = {};
async function open(path) {
  const ctx = await browser.newContext(phone), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200_000, uploadThroughput: 94_000 });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  // The clock of the page itself: from the start of the request to the first frame that has the title.
  await page.addInitScript(() => { const look = () => { const h = document.querySelector("h1"); if (h?.textContent.trim() && h.getClientRects().length) window.__title = performance.now(); else requestAnimationFrame(look); }; requestAnimationFrame(look); });
  await page.goto(`${URL}${path && `#/${path}`}`, { waitUntil: "commit" });
  await page.waitForFunction(ready, null, { polling: 50, timeout: 30000 });
  const r = await page.evaluate(() => {
    const end = (f) => Math.max(0, ...performance.getEntriesByType("resource").filter(f).map((e) => e.responseEnd)), js = performance.getEntriesByType("resource").filter((e) => /\.js$/.test(e.name));
    return { title: window.__title, usable: performance.now(), "main code arrived": end((e) => /index-[^/]*\.js$/.test(e.name)), "all code arrived": Math.max(...js.map((e) => e.responseEnd)), "font arrived": end((e) => /woff2/.test(e.name)), "data arrived": end((e) => /\/data\//.test(e.name)), "kB over the network": performance.getEntriesByType("resource").reduce((a, e) => a + e.encodedBodySize, 0) / 1000 };
  });
  await ctx.close();
  return r;
}
const todo = Array.from({ length: TIMES }, () => PAGES).flat();
await Promise.all(Array.from({ length: AT_ONCE }, async () => { for (let p = todo.shift(); p !== undefined; p = todo.shift()) (all[p] ??= []).push(await open(p)); }));
await browser.close();
const out = Object.fromEntries(PAGES.map((p) => [p || "home", Object.fromEntries(Object.keys(all[p][0]).map((k) => [k, Math.round(middle(all[p].map((r) => r[k])))]))]));
console.table(out);
const of = (k) => Object.values(out).map((r) => r[k]);
console.log(`title: middle ${middle(of("title"))} ms, slowest ${Math.max(...of("title"))} ms. Usable: middle ${middle(of("usable"))} ms, slowest ${Math.max(...of("usable"))} ms.`);
if (process.env.WRITE) { const f = "../results/site_checks.json", d = read(f); d.loading = Object.fromEntries(Object.entries(out).map(([p, r]) => [p, { title_ms: r.title, usable_ms: r.usable }])); writeFileSync(f, `${JSON.stringify(d, null, 1)}\n`); }
