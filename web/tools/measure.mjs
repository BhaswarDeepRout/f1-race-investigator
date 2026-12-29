// Frame rates, loading and behaviour of the built site: node tools/measure.mjs frames, then node tools/measure.mjs behaviour. Needs `npm run preview -- --port 4173`. Writes results/site_checks.json.
// Frame rates are measured in a real browser window on this computer, so windows open for about a minute.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { gzipSync } from "node:zlib";
import { drivers } from "./check-drivers.mjs";
import { chromium } from "playwright-core";

const URL = "http://127.0.0.1:4173/f1-race-investigator/";
const SIMULATED = JSON.parse(readFileSync("src/lib/simulated.json", "utf8"));
const part = process.argv[2] ?? "all", RESULT = "../results/site_checks.json", before = JSON.parse(readFileSync(RESULT, "utf8"));
const rate = {}, loading = {}, behaviour = {}, PAGES = ["drivers/teammates", "constructors/strengths", "drivers/pace", "drivers/ghost", "drivers/tyres", "races/forecast", "constructors/pits", "races/what-if", "races/strategist",
  "incidents/stewards", "incidents/consistency", "incidents/slow", "incidents/mistakes", "incidents/limits",
  "drivers/fingerprint", "drivers/similar", "drivers/perfect", "drivers/progress", "drivers/pressure",
  "drivers/racecraft", "races/overtake", "constructors/following", "races/safety", "races/turning",
  "constructors/fit", "constructors/upgrades", "constructors/development", "constructors/setup", "constructors/reliability",
  "constructors/driver-or-car", "races/rain-switch", "races/season", "races/ask", "races/report"], began = Date.now();
const real = part === "behaviour" ? null : await chromium.launch({ channel: "msedge", headless: false, args: ["--window-position=0,0", "--window-size=1460,1000"] });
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
  await page.waitForSelector("canvas, .trust, .asks, .checks-table tbody tr");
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
if (real) {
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
  p = await start(real, options, "#/drivers/ghost/2025-monaco?d=NOR", slower);
  r["ghost lap"] = await frames(p, 2500, () => press(p, "Start both"));
  await p.context().close();
  p = await start(real, options, "#/drivers/pace/2025-abu-dhabi", slower);
  r["race pace, rows changing places"] = await frames(p, 700, () => press(p, "Plain average"));
  await p.context().close();
  p = await start(real, options, "#/drivers/2024-sao-paulo", slower);
  r["group page, the circuit draws itself"] = await frames(p, 900, () => press(p, /Monaco 2025/));
  await p.context().close();
  p = await start(real, options, "", slower);
  r["how well, 35 marks move to their result"] = await frames(p, 1150, async () => { await p.evaluate(() => { location.hash = "#/how-well"; }); await p.waitForSelector(".marks"); });
  await p.context().close();
  p = await start(real, options, "", slower);
  r["speed wall turning"] = await frames(p, 2000, async () => {});
  r["track to trace"] = await frames(p, 1200, () => press(p, "Unroll the lap"));
  await p.waitForTimeout(300);
  r["rolling back up"] = await frames(p, 1200, () => press(p, "Roll it back up"));
  await p.context().close();
}
await real.close();
}

if (part !== "frames") {
const hidden = await chromium.launch({ channel: "msedge" }), phone = { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true };
// Loading on a normal mobile connection: 1.6 Mbit/s, 150 ms delay, slow processor, nothing cached.
// The three races that were first in the app. Every other race is opened page by page by check-races.mjs.
const HOMES = ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"];
const LOADS = [["home", ""], ["how well", "#/how-well"], ["incidents", "#/incidents/2024-sao-paulo"], ["drivers", "#/drivers/2025-monaco"], ["constructors", "#/constructors/2025-abu-dhabi"], ["races", "#/races/2024-sao-paulo"], ["replay", "#/replay/2024-sao-paulo"], ["teammates", "#/drivers/teammates/2024-sao-paulo"], ["car strengths", "#/constructors/strengths/2024-sao-paulo"], ["race pace", "#/drivers/pace/2024-sao-paulo"], ["ghost lap", "#/drivers/ghost/2024-sao-paulo"], ["tyres", "#/drivers/tyres/2025-abu-dhabi"], ["forecast", "#/races/forecast/2025-abu-dhabi"], ["pit lane", "#/constructors/pits/2025-abu-dhabi"], ["what if", "#/races/what-if/2025-abu-dhabi"], ["strategist", "#/races/strategist/2025-abu-dhabi"],
  ["steward agent", "#/incidents/stewards/2025-monaco"], ["consistency", "#/incidents/consistency/2025-monaco"], ["why slow", "#/incidents/slow/2025-monaco"], ["mistakes", "#/incidents/mistakes/2025-monaco"], ["track limits", "#/incidents/limits/2025-monaco"],
  ["fingerprint", "#/drivers/fingerprint/2025-monaco"], ["similar laps", "#/drivers/similar/2025-monaco"], ["perfect lap", "#/drivers/perfect/2025-monaco"], ["progress", "#/drivers/progress/2025-monaco"], ["pressure", "#/drivers/pressure/2025-monaco"],
  ["racecraft", "#/drivers/racecraft/2025-abu-dhabi"], ["overtake chance", "#/races/overtake/2025-abu-dhabi"], ["following", "#/constructors/following/2025-abu-dhabi"], ["safety car luck", "#/races/safety/2024-sao-paulo"], ["turning points", "#/races/turning/2024-sao-paulo"],
  ["track fit", "#/constructors/fit/2025-monaco"], ["upgrade tracker", "#/constructors/upgrades/2025-monaco"], ["development race", "#/constructors/development/2025-monaco"], ["set-up guess", "#/constructors/setup/2025-monaco"], ["reliability", "#/constructors/reliability/2025-monaco"],
  ["driver or car", "#/constructors/driver-or-car/2025-monaco"], ["rain switch point", "#/races/rain-switch/2024-sao-paulo"], ["season what-if", "#/races/season/2024-sao-paulo"], ["ask", "#/races/ask/2024-sao-paulo"], ["race report", "#/races/report/2024-sao-paulo"]];
const one = async ([name, hash]) => {
  const ctx = await hidden.newContext(phone), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
  await cdp.send("Network.enable");
  await cdp.send("Network.emulateNetworkConditions", { offline: false, latency: 150, downloadThroughput: 200_000, uploadThroughput: 94_000 });
  await cdp.send("Emulation.setCPUThrottlingRate", { rate: 4 });
  const began = Date.now();
  await page.goto(URL + hash, { waitUntil: "commit" });
  await page.waitForSelector("h1");
  const title = Date.now() - began;
  await page.waitForFunction(() => { if (document.querySelector(".checks-table tbody tr, .paces li, .feature .stints, .feature .graph, .feature .morph path, .lane li")) return true; const c = document.querySelector("canvas"); if (!c || !c.width) return false; const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data; for (let i = 3; i < d.length; i += 4 * 97) if (d[i] > 200) return true; return false; });
  loading[name] = { title_ms: title, circuit_visible_ms: Date.now() - began };
  await ctx.close();
};
await Promise.all(Array.from({ length: 4 }, async () => { while (LOADS.length) await one(LOADS.shift()); }));

// Pages that rightly say there is nothing to compare, so there is little to press.
const QUESTIONS = JSON.parse(readFileSync("../configs/questions.json", "utf8")).questions.map((q) => q.q);
const EMPTY = ["races/forecast 2024-sao-paulo", "constructors/following 2024-sao-paulo", "races/safety 2025-abu-dhabi", "races/safety 2025-monaco", "constructors/setup 2024-sao-paulo", "races/report 2024-sao-paulo", "races/report 2025-abu-dhabi", "races/report 2025-monaco"];
/** Every team, driver, step and ghost of a feature in one race: no error, and never a half-filled sentence or number. */
async function through(page, id) {
  const ctx = await hidden.newContext({ viewport: { width: 1440, height: 900 }, ...(page.startsWith("incidents") ? { reducedMotion: "reduce" } : {}) }), p = await ctx.newPage(), bad = [];
  p.on("console", (m) => m.type() === "error" && bad.push(m.text()));
  p.on("pageerror", (e) => bad.push(e.message));
  await p.goto(`${URL}#/${page}/${id}`);
  await p.waitForSelector(".trust");
  const seen = await p.evaluate(async (questions) => {
    const wait = () => new Promise((r) => setTimeout(r, 25)), out = [], set = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value").set;
    const look = () => out.push(document.querySelector(".said").innerText, document.querySelector(".feature").innerText, document.querySelector(".strip")?.innerText ?? "");
    look();
    for (const b of document.querySelectorAll(".split > .rail button, .bars button, .paces li button, .paces .zoom button, .ribbon button, .sets li button, .list button, .checks button, .alike button, .left-over button, .chase .choose .zoom button, .close-laps button, .moves-list li button, .odds button, .duels button, .lucky button, .turns-list button, .shares button, .days button, .picked .step, .who > .zoom button, .field .zoom button, .pad-top .zoom button, .tables button, .switches input, .tries button")) { b.click(); await wait(); look(); }
    const picks = document.querySelectorAll(".chase select");
    for (const s of picks) for (const o of [...s.querySelectorAll("option")]) { set.call(s, o.value); s.dispatchEvent(new Event("change", { bubbles: true })); await wait(); look(); }
    // Every test question, typed into the page.
    const box = document.querySelector(".feature form input");
    if (box) for (const q of questions) {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(box, q);
      box.dispatchEvent(new Event("input", { bubbles: true }));
      await wait();
      box.form.requestSubmit();
      // An answer may need the file of another race first.
      for (let i = 0; i < 200 && !document.querySelector(".feature").innerText.includes(q); i++) await wait();
      await wait();
      look();
      if (!document.querySelector(".feature").innerText.includes(q)) out.push("undefined: no answer to " + q);
    }
    // The report is read by scrolling, so go through all of it.
    for (const s of document.querySelectorAll(".tell")) { s.scrollIntoView({ block: "center", behavior: "instant" }); await wait(); look(); }
    // Every fifth lap of a slider, and every kind of tyre.
    for (const bar of document.querySelectorAll(".forecast input[type=range], .whatif input[type=range], .lap-slider input")) for (let v = Number(bar.min); v <= Number(bar.max); v += 5) { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(bar, String(v)); bar.dispatchEvent(new Event("input", { bubbles: true })); await wait(); look(); }
    for (let i = 0; i < document.querySelectorAll(".stops-edit .zoom button").length; i++) { document.querySelectorAll(".stops-edit .zoom button")[i].click(); await wait(); look(); }
    // The game to the flag: stay out as long as it is offered, and otherwise take the first call.
    for (let i = 0; i < 90 && document.querySelector(".calls"); i++) { const b = [...document.querySelectorAll(".calls button")], go = b.find((x) => /5 laps/.test(x.textContent)) ?? b[0]; if (/again/.test(go.textContent)) break; go.click(); await wait(); look(); }
    if (document.querySelector(".calls") && !/again/.test(document.querySelector(".calls").textContent)) out.push("undefined: the game does not end");
    return { tried: out.length / 3, odd: out.filter((t) => /undefined|NaN|null|Infinity/.test(t)).slice(0, 3) };
  }, QUESTIONS);
  await ctx.close();
  return bad.length || seen.odd.length || (seen.tried < 10 && !EMPTY.includes(`${page} ${id}`) && page !== "incidents/limits") ? `${page} ${id}: ${JSON.stringify({ bad: bad.slice(0, 3), ...seen })}` : null;
}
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
await Promise.all([
  async () => {
    // Six at a time, so that the computer keeps up.
    const todo = PAGES.flatMap((f) => ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map((id) => [f, id])), bad = [];
    await Promise.all(Array.from({ length: 6 }, async () => { while (todo.length) { const [f, id] = todo.shift(), r = await through(f, id).catch((e) => `${f} ${id}: ${e.message.split("\n")[0]}`); if (r) bad.push(r); } }));
    behaviour["feature pages: every team, driver, step and ghost opens without an error or a half-filled number"] = bad.length ? bad.join("; ") : true;
  },
  async () => {
    // A car that cannot be simulated: the page says so, shows no place, and leads to one that can.
    const shut = [];
    for (const [hash, kind] of [["races/what-if/2024-sao-paulo?d=", "what_if"], ["races/strategist/2025-abu-dhabi?d=", "game"]]) {
      const id = hash.split("/")[2].split("?")[0], r = SIMULATED[kind][id], q = await (await hidden.newContext({ viewport: { width: 1440, height: 900 } })).newPage(), bad = [];
      q.on("pageerror", (e) => bad.push(e.message));
      await q.goto(`${URL}#/${hash}${[...r.outside, ...r.too_wide][0]}`);
      await q.waitForSelector(".cannot button");
      const no = await q.locator(".said").innerText(), hides = !(await q.locator(".field").isVisible());
      await q.locator(".cannot button").first().click();
      await q.waitForSelector(".field", { state: "visible" });
      if (bad.length || !/cannot be simulated/.test(no) || !hides || /cannot/.test(await q.locator(".said").innerText())) shut.push(`${hash}: ${bad[0] ?? no}`);
      await q.context().close();
    }
    // The steward page keeps the outcome to itself until the visitor has decided, for every incident of every race.
    const early = [];
    await Promise.all(["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"].map(async (id) => {
      const q = await (await hidden.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" })).newPage(), d = JSON.parse(readFileSync(`public/data/races/${id}-stewards.json`, "utf8")).cases;
      await q.goto(`${URL}#/incidents/stewards/${id}`);
      await q.waitForSelector(".decide");
      for (let i = 0; i < d.length; i++) {
        await q.locator(".list button").nth(i).click();
        const before = await q.locator(".page").innerText();
        await q.locator(".decide button").nth(i % 3).click();
        await q.waitForSelector(".ends");
        const after = await q.locator(".ends").innerText(), n = await q.locator(".steps li").count();
        if (/reprimand|warning|-second penalty|no further action|a fine|The stewards\n/i.test(before) || !/The stewards/.test(after) || (i % 3 < 2) !== /\nYou\n|^You\n/m.test(after) || n !== (d[i].facts ? 4 : 3)) early.push(`${id} ${i}: ${after}`);
      }
      await q.context().close();
    }));
    behaviour["steward agent: no outcome before the visitor has decided, then every step and the real one"] = early.length ? early.slice(0, 3).join("; ") : true;
    // The agent opens checks by itself and stops, and a visitor can open one instead.
    const w = await (await hidden.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" })).newPage();
    await w.goto(`${URL}#/incidents/slow/2025-abu-dhabi?d=LEC`);
    await w.waitForSelector(".checks");
    await w.locator(".checks button").nth(4).click();
    const own = await w.locator('.checks [aria-pressed="true"]').count();
    await press(w, "Start again");
    await press(w, "Find out step by step");
    await w.waitForFunction(() => /Looks most like our artificial|Like none of our artificial/.test(document.querySelector(".causes").innerText));
    const opened = await w.locator('.checks [aria-pressed="true"]').count(), told = Number((await w.locator(".strip .in > div").nth(2).locator("b").innerText()));
    behaviour["why is this car slow: a visitor can open a check, and the questions open as many as it says and stop"] = own === 5 && opened - 4 === told ? true : `${own} ${opened} ${told}`;
    await w.context().close();
    // The driver pages keep the driver, and a newcomer gets no answer from the fingerprint.
    const f = await (await hidden.newContext({ viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" })).newPage(), wrong = [];
    f.on("pageerror", (e) => wrong.push(e.message));
    await f.goto(`${URL}#/drivers/fingerprint/2025-monaco?d=ANT`);
    await f.waitForSelector(".causes");
    const newcomer = await f.locator(".page").innerText();
    await f.locator(".trust .next a", { hasText: "Find similar laps" }).click();
    await f.waitForSelector(".alike button");
    const kept = await f.locator(".who .versus select").first().inputValue(), before = await f.locator(".tel h2").innerText();
    await f.locator(".alike button").nth(3).click();
    const after = await f.locator(".tel h2").innerText();
    behaviour["driver pages: a newcomer gets no answer, the driver stays, and another match changes the chart"] = !wrong.length && /has no answer for Antonelli/.test(newcomer) && kept === "ANT" && before !== after ? true : JSON.stringify([wrong, kept, before, after]);
    await f.context().close();
    behaviour["a car that cannot be simulated gets no place, and the page leads to one that can"] = shut.length ? shut.join("; ") : true;
    const p = await start(hidden, { viewport: { width: 1440, height: 900 }, reducedMotion: "reduce" }, "#/drivers/ghost/2025-monaco?d=NOR"), at = () => p.locator(".line input").inputValue();
    await press(p, "Start both");
    const a = await at();
    await p.waitForTimeout(2300);
    const b = await at();
    await p.locator(".line input").focus();
    await p.keyboard.press("End");
    const end = await p.locator(".field .live b").innerText(), say = await p.locator(".said").innerText();
    behaviour["ghost lap: moves in steps with motion off, works with the keyboard, and ends on the gap in the sentence"] = Number(b) > Number(a) && Math.abs(parseFloat(end) - parseFloat(say.match(/finishes ([0-9.]+)\s/)[1])) < 0.006;
    await p.context().close();
  },
  async () => {
    const p = await start(hidden, { viewport: { width: 1440, height: 900 } }, "#/drivers/pace/2025-abu-dhabi");
    await p.locator(".paces li button", { hasText: "Albon" }).click();
    await p.locator(".trust .next a", { hasText: "Teammate comparison" }).click();
    await p.waitForSelector(".rail");
    const team = await p.locator('.rail [aria-pressed="true"]').innerText(), hash = await p.evaluate(() => location.hash);
    await p.locator(".pick button", { hasText: "Monaco" }).click();
    await p.waitForFunction(() => location.hash.includes("2025-monaco"));
    // How long a phone with a processor 4 times slower needs to answer after a stop is moved.
    const q = await start(hidden, phone, "#/races/what-if/2025-abu-dhabi?d=LEC", 4);
    behaviour["what if: milliseconds until the answer changes, on a processor 4 times slower"] = await q.evaluate(async () => {
      const bar = document.querySelector(".stops-edit input"), said = document.querySelector(".said"), was = said.innerText, t0 = performance.now();
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(bar, "25");
      bar.dispatchEvent(new Event("input", { bubbles: true }));
      while (said.innerText === was && performance.now() - t0 < 8000) await new Promise((r) => requestAnimationFrame(r));
      return Math.round(performance.now() - t0);
    });
    await q.context().close();
    behaviour["the chosen race and driver stay when moving between features"] = /ALB/.test(team) && hash.includes("teammates/2025-abu-dhabi");
    await p.context().close();
  },
].map((f) => f()));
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
    const p = await start(hidden, { viewport: { width: 1440, height: 900 } }, ""), off = [], opened = {};
    p.on("pageerror", (e) => off.push(e.message));
    const wait = () => p.waitForSelector(".opens .feature:not(:has(.wait)) .title");
    for (const g of ["constructors", "incidents", "races", "drivers"]) {
      await p.locator(`.links a[href="#/${g}"]`).focus();
      await p.keyboard.press("Enter");
      await p.waitForFunction((g) => document.querySelector(".banner h1")?.textContent.toLowerCase() === g, g);
      const seen = new Set();
      for (const r of ["São Paulo", "Abu Dhabi", "Monaco"]) { await p.locator(".banner .pick button", { hasText: r }).click(); await p.waitForFunction((r) => document.querySelector(".asks h2").innerText.replaceAll("\u00a0", " ").includes(r), r); await wait(); seen.add(await p.locator(".tail .b").innerText()); }
      if (seen.size !== 3) off.push(`${g}: ${[...seen]}`);
      opened[g] = [...seen];
    }
    behaviour["group pages: the menu opens each one from the keyboard, and every race opens it with another feature"] = off.length ? off.join() : true;
    // The driver chosen on a group page is the one of its questions and of the page behind them.
    await p.locator(".asks select").selectOption("HAM");
    const asked = await p.locator(".asks li a").allInnerTexts();
    await p.locator(".every a", { hasText: "Perfect lap" }).focus();
    await p.keyboard.press("Enter");
    await p.waitForSelector(".trust");
    behaviour["group pages: the chosen driver is in the questions, and stays on the page behind them"] = asked.some((q) => /Hamilton/.test(q)) && (await p.locator(".who .versus select").first().inputValue()) === "HAM" ? true : asked.join(" | ");
    await p.goto(`${URL}#/how-well`);
    await p.waitForSelector(".checks-table tbody tr");
    const rows = () => p.locator(".checks-table tbody tr").count(), wrong = [], all = await rows();
    let sum = 0;
    for (const b of await p.locator(".sums button").all()) { const n = Number(await b.locator("b").innerText()); sum += n; await b.focus(); await p.keyboard.press("Enter"); if ((await rows()) !== n) wrong.push(`${n} against ${await rows()}`); await p.keyboard.press("Enter"); }
    await p.locator(".sums button").nth(1).click();
    await p.locator(".checks-table .zoom button", { hasText: "Drivers" }).click();
    const some = await rows(), link = await p.evaluate(() => location.hash), q = await start(hidden, { viewport: { width: 1440, height: 900 } }, link);
    if (all !== 35 || sum !== 35 || (await q.locator(".checks-table tbody tr").count()) !== some || !some) wrong.push(`${all} ${sum} ${some} ${link}`);
    behaviour["how well: every number shows as many rows, and the address opens the same rows again"] = wrong.length ? wrong.join() : true;
    await q.context().close();
    await p.context().close();
  },
  async () => {
    const wide = [], todo = [320, 390, 768, 1024, 1440].flatMap((width) => ["", "#/how-well", "#/incidents/2024-sao-paulo", "#/drivers/2025-monaco", "#/constructors/2025-abu-dhabi", "#/races/2024-sao-paulo", "#/replay/2025-monaco?lap=20", ...PAGES.map((f) => `#/${f}/2025-abu-dhabi`)].map((hash) => [width, hash]));
    await Promise.all(Array.from({ length: 5 }, async () => {
      for (let job = todo.shift(); job; job = todo.shift()) {
        const p = await start(hidden, { viewport: { width: job[0], height: 800 } }, job[1]);
        if (await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth)) wide.push(`${job[0]} ${job[1] || "home"}`);
        await p.context().close();
      }
    }));
    behaviour["group pages: the opening feature and the questions are about one driver"] = await drivers(HOMES).then((r) => (r.bad.length ? r.bad.join("; ") : true));
    behaviour["labels on the map keep off the lap counter, weather, flag and driver card, all race long"] = await labels();
    behaviour["no sideways scrolling from 320 to 1440 px"] = wide.length ? wide.join() : true;
  },
].map((f) => f()));
await hidden.close();
}

const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
const sizes = {};
for (const f of walk("dist")) sizes[f.replaceAll("\\", "/").replace("dist/", "").replace(/-[\w-]{8}\./, ".")] = { kb: Math.round(statSync(f).size / 102.4) / 10, compressed_kb: f.endsWith("woff2") ? undefined : Math.round(gzipSync(readFileSync(f)).length / 102.4) / 10 };
const out = { frames: part === "behaviour" ? before.frames : rate, loading: part === "frames" ? before.loading : loading, behaviour: part === "frames" ? before.behaviour : behaviour, sizes, total_kb: Math.round(walk("dist").reduce((s, f) => s + statSync(f).size, 0) / 1024) };
writeFileSync(RESULT, JSON.stringify(out, null, 1) + "\n");
for (const [k, v] of Object.entries(rate)) console.log(k, "\n   ", "fps" in v ? JSON.stringify(v) : Object.entries(v).map(([n, x]) => `${n}: ${x.fps} fps, slowest 5% ${x.slowest_5_percent_fps}, drawing ${x.drawing_ms} ms (${x.drawing_ms_slowest_5_percent})`).join("\n    "));
console.log(Math.round((Date.now() - began) / 1000), "seconds");
console.log(JSON.stringify({ loading, behaviour, total_kb: out.total_kb }, null, 1));
