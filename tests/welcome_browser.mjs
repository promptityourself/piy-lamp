// Walks through every step of the welcome page in a real browser, on Windows and Mac screens.
// Usage: PIY_PW_DIR=<folder with playwright installed> node tests/welcome_browser.mjs <page.html>
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";
import path from "node:path";

const require = createRequire(path.join(process.env.PIY_PW_DIR, "x.js"));
const { chromium } = require("playwright");
const url = pathToFileURL(path.resolve(process.argv[2])).href;
const fails = [];
const check = (ok, msg) => { if (!ok) fails.push(msg); };

const browser = await chromium.launch();
for (const [w, h] of [[1366, 768], [1920, 1080]]) {
  const p = await browser.newPage({ viewport: { width: w, height: h } });
  const errors = [];
  p.on("pageerror", e => errors.push(e.message));
  await p.goto(url);
  const scroll = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight);
  check(scroll <= 1, `${w}x${h}: the page scrolls by ${scroll}px`);
  for (const os of ["win", "mac"]) {
    await p.click(`#os-${os}`);
    const sizes = new Set();
    const cases = await p.locator(".case").count();
    for (let c = 0; c < cases - 1; c++) {
      await p.locator(".case").nth(c).click();
      const steps = await p.locator(".dots button").count();
      for (let s = 0; s < steps; s++) {
        if (s) await p.click("#next");
        const where = `${w}x${h} ${os} case ${c + 1} step ${s + 1}`;
        const scr = await p.locator(".screen").boundingBox();
        sizes.add(`${Math.round(scr.width)}x${Math.round(scr.height)}`);
        const band = await p.locator(".band").boundingBox();
        check(band && band.y >= scr.y && band.y + band.height <= scr.y + scr.height, `${where}: note leaves the screen`);
        const nav = await p.locator(".nav").boundingBox();
        check(nav.y + nav.height <= h, `${where}: buttons are below the window`);
        const title = await p.locator(".band h2").innerText();
        check(title.trim().length > 0, `${where}: no title`);
      }
    }
    check(sizes.size === 1, `${w}x${h} ${os}: screen size changes between steps: ${[...sizes]}`);
  }
  // Windows teaches wt; Mac shows a separate window for a new project
  await p.click("#os-win"); await p.locator(".case").nth(0).click(); await p.click("#next");
  check((await p.locator(".band .do").innerText()).includes("wt"), "Windows step 2 must teach wt");
  await p.click("#os-mac"); await p.locator(".case").nth(1).click(); await p.click("#next"); await p.click("#next");
  check(await p.locator(".screen .term").count() === 2, "Mac: a new project should open a second Terminal window");
  // keep and improve
  await p.click("#bm");
  check((await p.locator("#toast").innerText()).includes("D"), "Bookmark should show the keys");
  await p.click("#imp");
  check(await p.locator("#impdlg").isVisible(), "Improve this page should open its box");
  await p.keyboard.press("Escape");
  check(errors.length === 0, `${w}x${h}: page errors: ${errors.join("; ")}`);
  await p.close();
}
await browser.close();
if (fails.length) { console.log(fails.join("\n")); process.exit(1); }
console.log("welcome page: every step checked, no problems");
