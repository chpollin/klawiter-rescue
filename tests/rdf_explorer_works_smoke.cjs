// The works page forwards into the unit detail of the holdings page, where the
// timeline of a Wiki page's publications now stands. PLAYWRIGHT_DIR follows the
// workbench smoke-test convention, EXPLORER_URL names the running snapshot.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

async function check() {
  const browser = await chromium.launch({
    channel: process.env.PLAYWRIGHT_CHANNEL,
  });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8774/";

    // An old link to one page opens that page with its timeline.
    await page.goto(new URL("werke.html?seite=3&marke=3-1950-a", base).href);
    await page.waitForURL(/bestand\.html\?einheit=w3$/);
    await page.locator("#unit-text mark").first().waitFor();
    assert.match(await page.locator("#unit-title").innerText(), /^Amok/);

    // The bare address lands on the list sorted by publications.
    await page.goto(new URL("werke.html", base).href);
    await page.waitForURL(/bestand\.html\?sortierung=/);
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
