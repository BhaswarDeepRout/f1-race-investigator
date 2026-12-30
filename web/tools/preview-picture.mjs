// The picture that is shown when a link to the site is shared, and the icon for a phone's home screen: node tools/preview-picture.mjs. Drawn from the app itself, so nothing in it belongs to anyone else.
// Needs `npm run preview -- --port 4173`. Writes public/preview.png and public/icon.png.
import { chromium } from "playwright-core";

const URL = "http://127.0.0.1:4173/f1-race-investigator/", browser = await chromium.launch({ channel: "msedge" });
const app = await (await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, reducedMotion: "reduce" })).newPage();
await app.goto(`${URL}#/replay/2024-sao-paulo?lap=45&d=VER`);
await app.waitForSelector(".tower");
await app.evaluate(() => document.fonts.ready);
await app.waitForTimeout(1200);
const map = await app.evaluate(() => { const c = document.querySelector(".map canvas"); return { src: c.toDataURL("image/png"), w: c.clientWidth, h: c.clientHeight }; });
const font = await app.evaluate(() => [...document.fonts].map((f) => f.family)[0]);
await app.setViewportSize({ width: 1200, height: 630 });
await app.evaluate(({ map, font }) => {
  document.body.innerHTML = `<div style="position:fixed;inset:0;background:#0a0a0b;color:#fff;font-family:${font};overflow:hidden">
    <img src="${map.src}" style="position:absolute;right:-70px;top:${Math.round((630 - (map.h * 800) / map.w) / 2)}px;width:800px">
    <div style="position:absolute;inset:0;background:linear-gradient(90deg,#0a0a0b 36%,rgba(10,10,11,0) 62%)"></div>
    <div style="position:absolute;left:0;top:0;width:100%;height:12px;background:#e10600"></div>
    <div style="position:absolute;left:64px;top:64px;font-size:30px;font-weight:800;display:flex;align-items:center;gap:16px"><i style="width:38px;height:22px;background:#e10600;transform:skewX(-20deg)"></i>Race Investigator</div>
    <div style="position:absolute;left:64px;top:176px;font-size:98px;line-height:.95;font-weight:900;font-stretch:75%;width:560px">What really happened in the race?</div>
    <div style="position:absolute;left:64px;bottom:58px;font-size:27px;line-height:1.35;font-weight:600;color:#d6d3d5;width:520px">Replays and answers for the seasons 2024 to 2026. Unofficial.</div></div>`;
}, { map, font });
await app.waitForTimeout(400);
await app.screenshot({ path: "public/preview.png", scale: "css" });
const icon = await (await browser.newContext({ viewport: { width: 180, height: 180 } })).newPage();
await icon.setContent(`<body style="margin:0;background:#0a0a0b"><svg width="180" height="180" viewBox="0 0 32 32"><path d="M9 9h19l-5 14H4z" fill="#e10600"/></svg>`);
await icon.screenshot({ path: "public/icon.png" });
await browser.close();
