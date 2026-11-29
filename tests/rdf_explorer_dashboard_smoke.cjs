// Run against the local RDF explorer. PLAYWRIGHT_DIR follows the workbench smoke-test convention.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

const base = new URL("dashboard.html", process.env.EXPLORER_URL || "http://127.0.0.1:8774/").href;

async function ready(page) {
  await page.locator("#dash:not([hidden])").waitFor();
  await page.locator('[data-panel="holdings"] canvas').waitFor();
  await page.locator('[data-panel="time"] .time-bar').first().waitFor();
}

// Neither the document nor the filter column nor a panel body needs scrolling.
async function fits(page) {
  return page.evaluate(() => {
    const doc = document.scrollingElement;
    const over = (el) => el.scrollHeight - el.clientHeight > 1 || el.scrollWidth - el.clientWidth > 1;
    return {
      height: doc.scrollHeight,
      width: doc.scrollWidth,
      viewport: [innerWidth, innerHeight],
      scrolls: doc.scrollHeight > innerHeight || doc.scrollWidth > innerWidth,
      overflowing: [...document.querySelectorAll(".filters, .panel, .panel-body")]
        .filter(over)
        .map((el) => el.className + (el.dataset.panel ? ":" + el.dataset.panel : "")),
      filtersBottom: document.querySelector(".filters").getBoundingClientRect().bottom,
    };
  });
}

const figure = (page, name) => page.locator(`[data-panel="${name}"] .panel-figure`).innerText();

async function check() {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto(base);
    await ready(page);

    for (const size of [
      { width: 1366, height: 768 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(size);
      await page.waitForTimeout(200);
      const result = await fits(page);
      console.log("fit", JSON.stringify(result));
      assert.equal(result.scrolls, false, "document scrolls at " + size.width);
      assert.deepEqual(result.overflowing, [], "region needs scrolling at " + size.width);
      assert(result.filtersBottom <= size.height, "filter column runs below the screen");
    }

    // A criterion in the filter column narrows both panels.
    const holdingsBefore = await figure(page, "holdings");
    const timeBefore = await figure(page, "time");
    await page.locator("#f-typ-2").click();
    assert.equal(await page.locator("#f-typ-2").getAttribute("aria-pressed"), "true");
    assert.notEqual(await figure(page, "holdings"), holdingsBefore);
    assert.notEqual(await figure(page, "time"), timeBefore);
    assert.match(await page.locator("#criteria").innerText(), /Typ: Essay/);
    assert.match(page.url(), /k=typ%3A2|k=typ:2/);

    // A mark in the Zeit panel sets source and period for every panel.
    const narrowed = await figure(page, "holdings");
    await page.locator('[data-panel="time"] .time-item[aria-label="Wiki-Seiten, 1920–1949"]').click();
    assert.match(await page.locator("#criteria").innerText(), /Zeitraum: 1920–1949/);
    assert.match(await page.locator("#criteria").innerText(), /Quelle: Wiki-Seiten/);
    const holdingsAfter = await figure(page, "holdings");
    assert.notEqual(holdingsAfter, narrowed);
    assert.match(holdingsAfter, /, 0 Druckobjekte/);
    assert.equal(
      await page
        .locator('[data-panel="time"] .time-item[aria-label="Wiki-Seiten, 1920–1949"]')
        .getAttribute("aria-pressed"),
      "true",
    );
    // The Bestand deep link carries the criteria the holdings page reads.
    const deep = await page.locator("#title-holdings").getAttribute("href");
    assert.match(deep, /^bestand\.html\?/);
    assert.match(decodeURIComponent(deep), /k=typ:2/);
    assert.match(decodeURIComponent(deep), /k=zeit:1/);

    // Active criteria take room in the filter column; the screen still holds.
    const crowded = await fits(page);
    assert.equal(crowded.scrolls, false);
    assert.deepEqual(crowded.overflowing, [], "region needs scrolling with criteria");

    // The state survives a reload.
    await page.reload();
    await ready(page);
    assert.equal(await figure(page, "holdings"), holdingsAfter);
    assert.equal(await page.locator("#f-typ-2").getAttribute("aria-pressed"), "true");
    assert.match(await page.locator("#criteria").innerText(), /Zeitraum: 1920–1949/);

    // Keyboard on the Zeit chart: Enter on the focused bar releases both again.
    await page.locator('[data-panel="time"] .time-item[aria-label="Wiki-Seiten, 1920–1949"]').focus();
    await page.keyboard.press("Enter");
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Zeitraum/);
    await page.locator("#criteria-clear").waitFor({ state: "hidden" });
    await page.locator("#criteria button").first().click();
    assert.equal(await page.locator("#criteria button").count(), 0);

    // A cell opens its unit in the dialog; closing returns focus to the map.
    const canvas = page.locator('[data-panel="holdings"] canvas');
    const box = await canvas.boundingBox();
    await canvas.click({ position: { x: 1, y: 17 } });
    const dialog = page.locator("#unit-dialog");
    await dialog.waitFor();
    assert.equal(await dialog.evaluate((d) => d.open), true);
    assert.match(page.url(), /einheit=w/);
    assert((await page.locator("#unit-title").innerText()).length > 0);
    await page.keyboard.press("Escape");
    assert.equal(await dialog.evaluate((d) => d.open), false);
    await page.waitForFunction(() => !location.search.includes("einheit"));
    assert.equal(await page.evaluate(() => document.activeElement?.tagName), "CANVAS");
    // The same by keyboard: arrows choose a cell, Enter opens it.
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    await dialog.waitFor();
    await page.locator("#unit-close").click();
    assert.equal(await page.evaluate(() => document.activeElement?.tagName), "CANVAS");
    assert(box.width > 300);

    // A unit in the URL opens with its marked source text and print links.
    await page.goto(base + "?einheit=w3");
    await ready(page);
    await page.locator("#unit-text mark").first().waitFor();
    assert.equal(await page.locator("#unit-title").innerText(), "Amok. Novellen einer Leidenschaft");
    assert((await page.locator("#unit-text mark").count()) > 0);
    assert((await page.locator("#unit-links li").count()) > 0);
    assert((await page.locator("#unit-links line").count()) > 0);
    await page.keyboard.press("Escape");

    // Narrow screen: the panels stack and nothing scrolls sideways.
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(base);
    await ready(page);
    const narrow = await fits(page);
    assert(narrow.width <= 360, "horizontal scroll at 360 px: " + narrow.width);
    assert.deepEqual(errors, []);
    console.log("dashboard smoke ok");
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
