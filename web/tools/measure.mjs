// Frame rates, loading and behaviour of the built site: node tools/measure.mjs. Needs `npm run preview -- --port 4173`. Writes results/site_checks.json.
// Frame rates are measured in a real browser window on this computer, so windows open for about a minute.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { chromium } from "playwright-core";

const URL = "http://127.0.0.1:4173/f1-race-investigator/";
const real = await chromium.launch({ channel: "msedge", headless: false, args: ["--window-position=0,0", "--window-size=1460,1000"] });
const press = (page, name) => page.getByRole("button", { name, exact: typeof name === "string" }).first().click();

async function start(browser, options, hash, slower = 1) {
  const ctx = await browser.newContext(options), page = await ctx.newPage();
  // Time every frame's own work as well.
  await page.addInitScript(() => {
    const ask = window.requestAnimationFrame.bind(window);
    window.__work = [];
    window.requestAnimationFrame = (f) => ask((t) => { const a = performance.now(); f(t); window.__work.push(performance.now() - a); });
    window.__raw = ask;
  });
  await page.goto(URL + hash);
  await page.waitForSelector("canvas");
  await page.waitForTimeout(1500);
  if (slower > 1) await (await ctx.newCDPSession(page)).send("Emulation.setCPUThrottlingRate", { rate: slower });
  await page.waitForTimeout(slower > 1 ? 1500 : 300);
  return page;
}
/** Average frames a second, the slowest 5% of frames, and drawing time a frame. */
async function frames(page, ms, act) {
  await act();
  const r = await page.evaluate((ms) => new Promise((done) => {
    const f = [], t0 = performance.now();
    window.__work = [];
    const go = (t) => { f.push(t); if (performance.now() - t0 < ms) window.__raw(go); else done({ f, work: window.__work }); };
    window.__raw(go);
  }), ms);
  const d = r.f.slice(1).map((t, i) => t - r.f[i]).sort((a, b) => a - b), w = r.work.sort((a, b) => a - b), at = (list, q) => list[Math.min(list.length - 1, Math.floor(list.length * q))] ?? 0, one = (x) => Math.round(x * 10) / 10;
  const slowest = d.slice(Math.floor(d.length * 0.95));
  return { fps: one((1000 * d.length) / (r.f.at(-1) - r.f[0])), slowest_5_percent_fps: one(1000 / (slowest.reduce((a, b) => a + b, 0) / slowest.length)), drawing_ms: one(w.reduce((a, b) => a + b, 0) / Math.max(1, w.length)), drawing_ms_slowest_5_percent: one(at(w, 0.95)) };
}
const rate = {};
const blank = await (await real.newContext({ viewport: { width: 1440, height: 850 } })).newPage();
await blank.evaluate(() => { window.__raw = requestAnimationFrame.bind(window); window.__work = []; });
rate["empty page, for comparison"] = await frames(blank, 1500, async () => {});
await blank.context().close();
for (const [name, options, slower] of [
  ["laptop, normal resolution", { viewport: { width: 1440, height: 850 }, deviceScaleFactor: 1 }, 1],
  ["laptop, high resolution", { viewport: { width: 1440, height: 850 }, deviceScaleFactor: 2 }, 1],
  ["4 times slower, normal resolution", { viewport: { width: 1440, height: 850 }, deviceScaleFactor: 1 }, 4],
  ["4 times slower, high resolution", { viewport: { width: 1440, height: 850 }, deviceScaleFactor: 2 }, 4],
  ["phone size, 4 times slower, high resolution", { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }, 4],
]) {
  const r = (rate[name] = {});
  let p = await start(real, options, "#/replay/2024-sao-paulo?lap=45&d=VER", slower);
  r["replay at 10 times"] = await frames(p, 4000, async () => { await press(p, "Play"); await p.waitForTimeout(400); });
  r["replay at 60 times"] = await frames(p, 3000, () => press(p, "60×"));
  await press(p, "Pause");
  await p.locator("#telemetry .who").scrollIntoViewIfNeeded();
  r["zoom in the telemetry chart"] = await frames(p, 500, () => press(p, "Turns 4 and 5"));
  await p.context().close();
  p = await start(real, options, "", slower);
  r["speed wall turning"] = await frames(p, 2000, async () => {});
  r["track to trace"] = await frames(p, 1200, () => press(p, "Unroll the lap"));
  await p.waitForTimeout(300);
  r["rolling back up"] = await frames(p, 1200, () => press(p, "Roll it back up"));
  await p.context().close();
}
await real.close();

const hidden = await chromium.launch({ channel: "msedge" }), phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };
// Loading on a normal mobile connection: 1.6 Mbit/s, 150 ms delay, slow processor, nothing cached.
const loading = {};
await Promise.all([["home", ""], ["replay", "#/replay/2024-sao-paulo"]].map(async ([name, hash]) => {
  const ctx = await hidden.newContext(phone), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200_000, uploadThroughput: 94_000 });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  const began = Date.now();
  await page.goto(URL + hash, { waitUntil: "commit" });
  await page.waitForSelector("h1");
  const title = Date.now() - began;
  await page.waitForFunction(() => { const c = document.querySelector("canvas"); if (!c || !c.width) return false; const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4 * 97) if (d[i] > 200) return true; return false; });
  loading[name] = { title_ms: title, circuit_visible_ms: Date.now() - began };
  await ctx.close();
}));

const behaviour = {};
/** Steps through the three races at both sizes. The words are measured on the page itself, not taken from the map. */
async function labels() {
  const bad = [];
  await Promise.all([1440, 390].flatMap((width) => ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map(async (id) => {
    const ctx = await hidden.newContext({ viewport: { width, height: 900 } }), p = await ctx.newPage();
    await p.goto(`${URL}#/replay/${id}?lap=2`);
    await p.waitForSelector(".map .now");
    await p.waitForTimeout(800);
    const r = await p.evaluate(async () => {
      const bar = document.querySelector('.rep ~ * input[type=range], input[type=range]'), set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set, m = window.__map, canvas = document.querySelector(".map canvas");
      let seen = 0, over = 0, lost = 0;
      for (let k = 0; k < 160; k++) {
        set.call(bar, String(Number(bar.min) + ((Number(bar.max) - Number(bar.min)) * (k + 0.5)) / 160));
        bar.dispatchEvent(new Event("input", { bubbles: true }));
        await new Promise((r) => setTimeout(r, 25));
        const o = canvas.getBoundingClientRect(), words = [...document.querySelectorAll(".now .lap, .now .wx, .map .flag, .map .big")].map((e) => e.getBoundingClientRect()).filter((b) => b.width);
        if (m.labels.length && !m.labels.some((l) => l.code === m.picked) && m.shown().some((c) => c.code === m.picked)) lost++;
        for (const { box: b } of m.labels) {
          seen++;
          if (words.some((w) => b.x0 + o.left < w.right && b.x1 + o.left > w.left && b.y0 + o.top < w.bottom && b.y1 + o.top > w.top)) over++;
        }
      }
      return { seen, over, lost };
    });
    if (r.over || r.lost || r.seen < 200) bad.push(`${id} at ${width}: ${JSON.stringify(r)}`);
    await ctx.close();
  })));
  return bad.length ? bad.join("; ") : true;
}
const clockOf = (p) => p.locator(".line input").inputValue();
await Promise.all([
  async () => {
    const p = await start(hidden, { viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" }, "#/replay/2024-sao-paulo");
    await press(p, "Play");
    const lights = await p.locator(".lights").count(), a = await clockOf(p);
    await p.waitForTimeout(3300);
    behaviour["motion off: no start lights, and the replay moves in steps"] = lights === 0 && a !== (await clockOf(p));
    await p.goto(URL + "#/");
    await p.waitForSelector("text=Unroll the lap");
    await press(p, "Unroll the lap");
    await p.waitForTimeout(80);
    behaviour["motion off: the chart appears at once, and nothing moves by itself"] = await p.evaluate(async () => { const c = document.querySelector(".hero canvas"), a = c.toDataURL(); await new Promise((r) => setTimeout(r, 400)); return a === c.toDataURL(); });
    await p.context().close();
  },
  async () => {
    const p = await start(hidden, { viewport: { width: 1440, height: 900 } }, "#/replay/2025-monaco?lap=10");
    await p.locator(".map").focus();
    const a = await clockOf(p);
    await p.keyboard.press("ArrowRight");
    const b = await clockOf(p);
    await p.keyboard.press(" ");
    await p.waitForTimeout(500);
    const playing = await p.getByRole("button", { name: "Pause" }).isVisible();
    await p.keyboard.press(" ");
    await p.locator(".chart").focus();
    await p.keyboard.press("ArrowRight");
    const chart = await p.locator(".chart").getAttribute("aria-valuetext");
    await p.locator(".stand canvas").focus();
    await p.keyboard.press("ArrowRight");
    const wall = await p.locator(".stand canvas").getAttribute("aria-valuetext");
    behaviour["keyboard: replay, telemetry chart and speed wall"] = Number(b) - Number(a) === 10 && playing && /Gap/.test(chart) && /kilometres an hour/.test(wall);
    await p.context().close();
  },
  async () => {
    const p = await start(hidden, { viewport: { width: 1440, height: 900 } }, "");
    await press(p, "Unroll the lap");
    await p.mouse.click(700, 640);
    await p.waitForTimeout(60);
    await p.mouse.move(720, 640);
    await p.waitForTimeout(120);
    const a = await p.locator(".hero .live b").innerText();
    await p.mouse.move(300, 640);
    await p.waitForTimeout(120);
    behaviour["a tap skips the unrolling, and the marker follows the pointer"] = a !== (await p.locator(".hero .live b").innerText());
    await p.context().close();
  },
  async () => {
    const p = await start(hidden, { viewport: { width: 1440, height: 900 } }, "");
    const off = [];
    for (const g of ["constructors", "incidents", "races", "drivers"]) {
      await p.locator(`.links a[href="#/${g}"]`).evaluate((a) => a.click());
      await p.waitForTimeout(2200);
      const top = await p.evaluate((g) => { const r = document.getElementById(g).getBoundingClientRect(), end = scrollY + innerHeight >= document.documentElement.scrollHeight - 2; return end ? 0 : r.top; }, g);
      if (Math.abs(top) > 4) off.push(`${g} ${Math.round(top)}`);
      await p.evaluate(() => scrollTo({ top: 0, behavior: "instant" }));
      await p.waitForTimeout(100);
    }
    behaviour["the four links land on their panels"] = off.length ? off.join() : true;
    await p.context().close();
  },
  async () => {
    const wide = [];
    for (const width of [320, 390, 768, 1024, 1440]) for (const hash of ["", "#/replay/2025-monaco?lap=20"]) {
      const p = await start(hidden, { viewport: { width, height: 800 } }, hash);
      if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) wide.push(`${width} ${hash || "home"}`);
      await p.context().close();
    }
    behaviour["labels on the map keep off the lap counter, weather, flag and driver card, all race long"] = await labels();
    behaviour["no sideways scrolling from 320 to 1440 px"] = wide.length ? wide.join() : true;
  },
].map((f) => f()));
await hidden.close();

const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
const sizes = {};
for (const f of walk("dist")) sizes[f.replaceAll("\\", "/").replace("dist/", "").replace(/-[\w-]{8}\./, ".")] = { kb: Math.round(statSync(f).size / 102.4) / 10, compressed_kb: f.endsWith("woff2") ? undefined : Math.round(gzipSync(readFileSync(f)).length / 102.4) / 10 };
const out = { frames: rate, loading, behaviour, sizes, total_kb: Math.round(walk("dist").reduce((s, f) => s + statSync(f).size, 0) / 1024) };
writeFileSync("../results/site_checks.json", JSON.stringify(out, null, 1) + "\n");
for (const [k, v] of Object.entries(rate)) console.log(k, "\n   ", "fps" in v ? JSON.stringify(v) : Object.entries(v).map(([n, x]) => `${n}: ${x.fps} fps, slowest 5% ${x.slowest_5_percent_fps}, drawing ${x.drawing_ms} ms (${x.drawing_ms_slowest_5_percent})`).join("\n    "));
console.log(JSON.stringify({ loading, behaviour, total_kb: out.total_kb }, null, 1));
