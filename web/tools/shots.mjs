// Screenshots of the built site for review: node tools/shots.mjs [only]. Needs `npm run preview -- --port 4173`. Saved outside the repo.
import { mkdirSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { chromium } from "playwright-core";

const OUT = join(homedir(), "f1data", "preview", "milestone7-part1"), URL = "http://127.0.0.1:4173/f1-race-investigator/", only = process.argv[2] ?? "";
mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ channel: "msedge" }), problems = [];
const sizes = { desktop: { viewport: { width: 1440, height: 900 } }, tablet: { viewport: { width: 820, height: 1180 }, hasTouch: true }, phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true } };

async function open(size, hash, race) {
  const ctx = await browser.newContext(sizes[size]);
  if (race) await ctx.addInitScript((r) => localStorage.setItem("race", r), race);
  const page = await ctx.newPage();
  page.on("console", (m) => m.type() === "error" && problems.push(`${size} ${hash}: ${m.text()}`));
  page.on("pageerror", (e) => problems.push(`${size} ${hash}: ${e.message}`));
  await page.goto(URL + hash);
  await page.waitForSelector("canvas, .asks .hm, .checks-table tbody tr, .paces, .feature .stints, .feature .graph, .feature .morph");
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(1500);
  return page;
}
const shot = (page, name) => page.screenshot({ path: join(OUT, `${name}.png`) });
const to = async (page, what, wait = 900) => { await page.waitForSelector(what); await page.evaluate((s) => document.querySelector(s).scrollIntoView({ block: "start", behavior: "instant" }), what); await page.waitForTimeout(wait); };
const press = (page, name) => page.getByRole("button", { name }).first().click();

const jobs = [];
for (const size of ["desktop", "phone"]) {
  jobs.push([`${size}-home`, async () => {
    const p = await open(size, "");
    await shot(p, `${size}-home-1-hero`);
    await to(p, "#race", 1600);
    await p.waitForSelector(".tower");
    await p.waitForTimeout(1500);
    await shot(p, `${size}-home-2-race`);
    await to(p, "#telemetry");
    await shot(p, `${size}-home-3-telemetry`);
    await press(p, "Turns 1 to 3");
    await p.waitForTimeout(900);
    const b = await p.locator(".chart").boundingBox();
    await p.mouse.move(b.x + b.width * 0.42, b.y + b.height * 0.3);
    await p.waitForTimeout(150);
    await shot(p, `${size}-home-4-zoom`);
    for (const [g, n] of [["#incidents", 5], ["#constructors", 6]]) { await to(p, g, 500); await shot(p, `${size}-home-${n}-${g.slice(1)}`); }
    if (size === "phone") for (const [g, n] of [["#drivers", 7], ["#races", 8]]) { await to(p, g, 500); await shot(p, `${size}-home-${n}-${g.slice(1)}`); }
    await p.context().close();
  }]);
  jobs.push([`${size}-replay`, async () => {
    const p = await open(size, "#/replay/2024-sao-paulo?lap=27&d=VER");
    await press(p, "Play");
    await p.waitForTimeout(1600);
    await shot(p, `${size}-replay-1-playing`);
    await press(p, "Pause");
    await to(p, "#telemetry");
    await shot(p, `${size}-replay-2-telemetry`);
    await to(p, ".stand", 1500);
    await shot(p, `${size}-replay-3-wall`);
    await p.context().close();
    const q = await open(size, "#/replay/2024-sao-paulo?t=2900&d=VER");
    await shot(q, `${size}-replay-4-red-flag`);
    await q.context().close();
  }]);
  jobs.push([`${size}-others`, async () => {
    for (const id of ["2025-abu-dhabi", "2025-monaco"]) {
      const p = await open(size, `#/replay/${id}?lap=25`);
      await shot(p, `${size}-${id}-replay`);
      await p.context().close();
    }
  }]);
  jobs.push([`${size}-unroll`, async () => {
    const p = await open(size, "");
    await shot(p, `${size}-track-to-trace-1-start`);
    // Hold the animation clock, so that every frame is exact.
    await p.evaluate(() => {
      const wait = [], t0 = performance.now();
      performance.now = () => window.__at ?? t0;
      window.requestAnimationFrame = (f) => wait.push(f);
      window.__run = (ms) => { for (let t = window.__done ?? 0; t <= ms; t += 25) { window.__at = t0 + t; for (const f of wait.splice(0)) f(t0 + t); window.__done = t + 25; } };
    });
    await p.waitForTimeout(80);
    await p.evaluate(() => [...document.querySelectorAll("button")].find((b) => b.textContent === "Unroll the lap").click());
    for (const [ms, name] of [[350, "2a-early"], [600, "2-middle"], [900, "2b-late"], [1500, "3-end"]]) { await p.evaluate((v) => window.__run(v), ms); await p.waitForTimeout(name === "3-end" ? 400 : 80); await shot(p, `${size}-track-to-trace-${name}`); }
    await p.context().close();
  }]);
}
// The pages that hold the app together, at the three widths.
for (const size of ["desktop", "tablet", "phone"]) for (const [name, hash] of [["home", ""], ["how-well", "#/how-well"], ["how-well-failed", "#/how-well?state=failed&group=drivers"], ...[["incidents", "2024-sao-paulo"], ["drivers", "2025-monaco"], ["constructors", "2025-abu-dhabi"], ["races", "2024-sao-paulo"]].map(([g, r]) => [g, `#/${g}/${r}`])]) jobs.push([`page-${size}-${name}`, async () => {
  const p = await open(size, hash);
  await shot(p, `page-${size}-${name}-1`);
  await p.screenshot({ path: join(OUT, `page-${size}-${name}-2-whole.png`), fullPage: true });
  const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (wide > 0) problems.push(`${size} ${name}: ${wide} px too wide`);
  await p.context().close();
}]);
// The telemetry chart on close pairs: teammates 0.015 s apart, two teams 0.04 s apart, and teammates 0.035 s apart on a street circuit.
for (const [name, id, a, b] of [["norris-piastri", "2024-sao-paulo", "NOR", "PIA"], ["leclerc-piastri", "2025-abu-dhabi", "LEC", "PIA"], ["hamilton-leclerc", "2025-monaco", "HAM", "LEC"], ["alonso-bearman", "2024-sao-paulo", "ALO", "BEA"]]) jobs.push([`pair-${name}`, async () => {
  for (const size of ["desktop", "phone"]) {
    const p = await open(size, `#/replay/${id}?lap=end&d=${a}&vs=${b}`);
    await to(p, "#telemetry .who", 700);
    const zooms = await p.locator(".zoom button").count();
    await shot(p, `pair-${name}-${size}-full`);
    for (let i = 1; i < zooms; i++) { await p.locator(".zoom button").nth(i).click(); await p.waitForTimeout(750); if (size === "desktop" || i === 2) await shot(p, `pair-${name}-${size}-zoom${i}`); }
    await p.context().close();
  }
}]);
// The feature pages, each on one of the three races, whole page and first screen.
const FEATURES = [["driver-or-car", "constructors/driver-or-car/2025-abu-dhabi?d=VER", "Cars"], ["rain-switch", "races/rain-switch/2024-sao-paulo", "Netherlands 2023"], ["season", "races/season/2024-sao-paulo", "Most wins first"], ["ask", "races/ask/2024-sao-paulo", "Which lap decided the race?"], ["report", "races/report/2024-sao-paulo", null],
  ["fit", "constructors/fit/2025-monaco", "In the race"], ["upgrades", "constructors/upgrades/2024-sao-paulo?t=Mercedes", null], ["development", "constructors/development/2024-sao-paulo?t=Red Bull Racing", "Play the season"], ["setup", "constructors/setup/2025-abu-dhabi", "Usual this season"], ["reliability", "constructors/reliability/2025-monaco?t=Aston Martin", null],
  ["racecraft", "drivers/racecraft/2025-abu-dhabi?d=HAM", null], ["overtake", "races/overtake/2025-abu-dhabi?d=HAM", null], ["following", "constructors/following/2025-abu-dhabi", null], ["safety", "races/safety/2024-sao-paulo?d=VER", "Before"], ["turning", "races/turning/2024-sao-paulo", null],
  ["fingerprint", "drivers/fingerprint/2025-abu-dhabi?d=NOR", null], ["similar", "drivers/similar/2025-abu-dhabi?d=LEC", null], ["perfect", "drivers/perfect/2025-monaco?d=PIA", "Race"], ["progress", "drivers/progress/2025-abu-dhabi?d=HAM", null], ["pressure", "drivers/pressure/2025-monaco?d=ALO", "The last 10 laps"],
  ["stewards", "incidents/stewards/2024-sao-paulo", "Penalty"], ["consistency", "incidents/consistency/2025-monaco", null], ["slow", "incidents/slow/2025-abu-dhabi?d=NOR&lap=18", "Find out step by step"], ["mistakes", "incidents/mistakes/2024-sao-paulo", null], ["limits", "incidents/limits/2025-monaco", "Turn 1"],
  ["teammates", "drivers/teammates/2025-abu-dhabi?d=NOR", null], ["strengths", "constructors/strengths/2025-monaco?", "Medium corners"], ["pace", "drivers/pace/2024-sao-paulo", "Take them out one by one"], ["ghost", "drivers/ghost/2025-monaco?d=NOR&vs=then LEC", "Start both"], ["replay-words", "replay/2024-sao-paulo?lap=45&d=OCO", "Play"],
  ["tyres", "drivers/tyres/2025-abu-dhabi", "Medium"], ["forecast", "races/forecast/2025-abu-dhabi", "Show what happened"], ["pits", "constructors/pits/2025-monaco", null], ["what-if", "races/what-if/2025-abu-dhabi?d=LEC", null], ["strategist", "races/strategist/2025-abu-dhabi?d=LEC", "Stay out 5 laps"]];
for (const size of ["desktop", "phone"]) for (const [name, hash, act] of FEATURES) jobs.push([`feature-${size}-${name}`, async () => {
  const p = await open(size, `#/${hash}`);
  await shot(p, `${size}-${name}-1`);
  await p.screenshot({ path: join(OUT, `${size}-${name}-2-whole.png`), fullPage: true });
  if (act) {
    await press(p, act);
    await p.waitForTimeout(name === "ghost" ? 9000 : ["slow", "stewards"].includes(name) ? 5000 : 1750);
    await shot(p, `${size}-${name}-3-moving`);
  }
  // Nothing may stick out to the side.
  const wide = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  if (wide > 0) problems.push(`${size} ${name}: ${wide} px too wide`);
  await p.context().close();
}]);
const todo = jobs.filter(([n]) => n.includes(only));
await Promise.all(todo.map(([n, f]) => f().catch((e) => problems.push(`${n}: ${e.message.split("\n")[0]}`))));
await browser.close();
console.log(todo.length, "sets saved to", OUT);
console.log(problems.length ? [...new Set(problems)].join("\n") : "no errors");
