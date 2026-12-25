// Opens index.html in a real browser (Playwright) and saves screenshot.png.
import { chromium } from "playwright";
import { pathToFileURL } from "node:url";
import { resolve } from "node:path";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 900, height: 500 } });
await page.goto(pathToFileURL(resolve("index.html")).href);
const badge = await page.textContent("#ok");
await page.screenshot({ path: "screenshot.png" });
await browser.close();
console.log(badge === "Browser tester: OK" ? "browser test: OK (screenshot.png saved)" : "browser test: FAILED");
process.exit(badge === "Browser tester: OK" ? 0 : 1);
