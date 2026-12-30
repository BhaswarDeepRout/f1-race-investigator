// The three pictures of the app in the README: node tools/readme-pictures.mjs. Needs `npm run preview -- --port 4173`, or SITE=<address>. Writes docs/img/app-*.png.
import { chromium } from "playwright-core";

const URL = process.env.SITE ?? "http://127.0.0.1:4173/f1-race-investigator/", OUT = "../docs/img/";
const DESKTOP = { viewport: { width: 1280, height: 800 } }, PHONE = { viewport: { width: 390, height: 780 }, isMobile: true, hasTouch: true, deviceScaleFactor: 1.5 };
const browser = await chromium.launch({ channel: "msedge" });

async function picture(name, path, how, act) {
  const page = await (await browser.newContext(how)).newPage();
  await page.goto(URL + path);
  await page.waitForTimeout(4500);
  await act?.(page);
  await page.screenshot({ path: `${OUT}app-${name}.png` });
}
await Promise.all([
  picture("replay", "#/replay/2026-miami", DESKTOP, async (p) => {
    await p.locator('input[type="range"]').first().focus();
    await p.keyboard.press("End");
    await p.waitForTimeout(300);
    await p.evaluate(() => { const s = document.querySelector('input[type="range"]'), set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set; set.call(s, String(Number(s.max) * 0.42)); s.dispatchEvent(new Event("input", { bubbles: true })); document.activeElement?.blur(); });
    await p.waitForTimeout(1500);
    await p.evaluate(() => scrollTo(0, 0));
    await p.waitForTimeout(500);
  }),
  picture("pace", "#/drivers/pace/2025-british", PHONE),
  picture("fingerprint", "#/drivers/fingerprint/2025-british", PHONE),
]);
await browser.close();
