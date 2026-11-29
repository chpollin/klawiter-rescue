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
    assert.match(await page.locator("#pick-title").innerText(), /Seitenart ohne Publikation/);
    // Loss rule: no publication on a page function without a publication layer is
    // expected, so no loss strand runs into that node.
    assert.match(await page.locator("#pick-definition").innerText(), /erwartet, kein Verlust/);
    const intoExpected = await page
      .locator("#route .flow")
      .evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")).filter((l) => / nach Seitenart ohne Publikation/.test(l)));
    assert(intoExpected.length > 0);
    assert(intoExpected.every((label) => !label.includes("verloren")), "an expected outcome counts as a loss");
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

    // Lost values run as strands through their links; the figure fits its
    // region at this width even with the list below it, so nothing scrolls sideways.
    await page.goto(base + "felder.html?merkmal=Ort&wahl=3.4");
    await page.locator("#pick-table tbody tr").first().waitFor();
    assert((await page.locator("#route .flow-lost").count()) > 0);
    // Headless browsers hide scrollbars; the late page scrollbar that once
    // narrowed the region needs classic ones, so this check runs in its own browser.
    const classic = await chromium.launch({
      channel: process.env.PLAYWRIGHT_CHANNEL,
      ignoreDefaultArgs: ["--hide-scrollbars"],
    });
    try {
      const wide = await classic.newPage({ viewport: { width: 1920, height: 900 } });
      await wide.goto(base + "felder.html?merkmal=Ort&wahl=3.4");
      await wide.locator("#pick-table tbody tr").first().waitFor();
      await wide.waitForTimeout(300);
      const region = await wide.locator(".route-scroll").evaluate((el) => [el.scrollWidth, el.clientWidth]);
      assert(region[0] <= region[1], "route region scrolls sideways: " + region);
    } finally {
      await classic.close();
    }

    // The switch hides the pairs without a value; the columns still partition the pairs.
    const gapKeys = '#route .node rect[data-key="0.2"], #route .node rect[data-key="0.3"]';
    assert((await page.locator(gapKeys).count()) > 0);
    await page.locator("#route-values").click();
    assert.equal(await page.locator("#route-values").getAttribute("aria-pressed"), "true");
    assert.equal(new URL(page.url()).searchParams.get("werte"), "1");
    assert.match(await page.locator("#route-total").innerText(), /mit Wert$/);
    assert.equal(await page.locator(gapKeys).count(), 0);
    const valued = number((await page.locator("#route-total").innerText()).match(/^[\d.]+/)[0]);
    assert(valued < perField);
    for (const col of [0, 1, 2, 3]) assert.equal(await column(page, col), valued);
    await page.reload();
    await page.locator("#route .node rect").first().waitFor();
    assert.equal(await page.locator("#route-values").getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator(gapKeys).count(), 0);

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
