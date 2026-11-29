// Run against the local RDF explorer's field route page. PLAYWRIGHT_DIR follows the workbench smoke-test convention.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

const number = (text) => Number(text.replace(/\./g, ""));

// Sum of the pairs of one column, read from the nodes' accessible names.
async function column(page, col) {
  const labels = await page
    .locator(`#route .node rect[data-key^="${col}."]`)
    .evaluateAll((nodes) => nodes.map((n) => n.getAttribute("aria-label")));
  return labels.reduce((sum, label) => sum + number(label.match(/([\d.]+) Paare?$/)[1]), 0);
}

async function check() {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8774/";
    await page.goto(base + "felder.html");
    await page.locator("#route .node rect").first().waitFor();

    // Composition: every column partitions the same pairs, and the total is pages times six fields.
    const total = number((await page.locator("#route-total").innerText()).match(/^[\d.]+/)[0]);
    for (const col of [0, 1, 2, 3]) assert.equal(await column(page, col), total);
    await page.locator("#route-field").selectOption("Ort");
    const perField = number((await page.locator("#route-total").innerText()).match(/^[\d.]+/)[0]);
    assert.equal(perField * 6, total);
    assert.equal(new URL(page.url()).searchParams.get("merkmal"), "Ort");

    // Keyboard selection of a node lists the pages behind it, each opening the holdings page.
    await page.locator('#route [data-key="3.4"]').focus();
    await page.keyboard.press("Enter");
    assert.match(await page.locator("#pick-title").innerText(), /Seite ohne Publikation/);
    assert.equal(new URL(page.url()).searchParams.get("wahl"), "3.4");
    assert(await page.locator("#pick-table").isVisible());
    const href = await page.locator("#pick-table tbody a").first().getAttribute("href");
    assert.match(href, /^bestand\.html\?einheit=w\d+&merkmal=Ort$/);
    assert.equal(
      await page.evaluate(() => document.activeElement?.dataset.key),
      "3.4",
    );

    // State survives a reload, and Escape clears the selection.
    await page.reload();
    await page.locator("#pick-table tbody tr").first().waitFor();
    assert.equal(await page.locator("#route-field").inputValue(), "Ort");
    await page.keyboard.press("Escape");
    assert(await page.locator("#pick-table").isHidden());
    assert.equal(new URL(page.url()).searchParams.get("wahl"), null);

    // A flow selects the pairs of one origin between two stages.
    // Flows overlap, so a click at a bounding-box centre may hit another one; the flow is pressed directly.
    await page.locator('#route .flow[data-key="0.1.0.1"]').dispatchEvent("click");
    assert.match(await page.locator("#pick-title").innerText(), /^LLM-Ergänzung nach Textstelle/);
    assert.equal(await page.locator("#route .flow-picked").count() > 0, true);

    // The page function filter narrows the pairs; an invalid pick in the URL is dropped.
    await page.goto(base + "felder.html?merkmal=Verlag&seite=author-page&wahl=9.9");
    await page.locator("#route .node rect").first().waitFor();
    assert.equal(await page.locator("#route-kind").inputValue(), "author-page");
    assert(await page.locator("#pick-table").isHidden());

    await page.goto(base + "felder.html?wahl=0.0");
    await page.locator("#pick-table tbody a").first().click();
    await page.locator("#unit-title").waitFor();
    assert.match(new URL(page.url()).searchParams.get("einheit"), /^w\d+$/);

    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(base + "felder.html?wahl=3.4");
    await page.locator("#pick-table tbody tr").first().waitFor();
    assert.equal(
      await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
      0,
    );
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
