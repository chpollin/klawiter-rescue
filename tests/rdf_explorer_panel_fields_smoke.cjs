// Run against the local RDF explorer's dashboard, Feldweg panel. PLAYWRIGHT_DIR follows the workbench smoke-test convention.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

const base = new URL("dashboard.html", process.env.EXPLORER_URL || "http://127.0.0.1:8774/").href;
const panel = '[data-panel="fields"]';

async function ready(page) {
  await page.locator("#dash:not([hidden])").waitFor();
  await page.locator('[data-panel="holdings"] .holdings-seg').first().waitFor();
  await page.locator(`${panel} .fields-flow`).first().waitFor();
}

const figure = (page, name) => page.locator(`[data-panel="${name}"] .panel-figure`).innerText();
const number = (text) => Number(text.match(/([\d.]+) Wiki-Seiten?/)[1].replace(/\./g, ""));

// Neither the document nor a panel body needs scrolling.
async function fits(page) {
  return page.evaluate(() => {
    const doc = document.scrollingElement;
    const over = (el) => el.scrollHeight - el.clientHeight > 1 || el.scrollWidth - el.clientWidth > 1;
    return {
      scrolls: doc.scrollHeight > innerHeight || doc.scrollWidth > innerWidth,
      overflowing: [...document.querySelectorAll(".filters, .panel, .panel-body")]
        .filter(over)
        .map((el) => el.className + (el.dataset.panel ? ":" + el.dataset.panel : "")),
    };
  });
}

async function check() {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
  try {
    const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    await page.goto(base);
    await ready(page);

    // Default state: the shared field, one number at rest, bands of both kinds.
    const start = await figure(page, "fields");
    assert.match(start, /^Verlag auf [\d.]+ Wiki-Seiten$/);
    const [wiki] = await page.evaluate(() => [
      Number(document.querySelector('[data-panel="holdings"] .panel-figure').textContent.match(/^[\d.]+/)[0].replace(/\./g, "")),
    ]);
    assert.equal(number(start), wiki);
    assert((await page.locator(`${panel} .fields-flow.is-loss`).count()) > 0, "no loss band drawn");
    assert((await page.locator(`${panel} .fields-flow.is-plain`).count()) > 0, "no ordinary band drawn");
    assert.equal(await page.locator(`${panel} h2, ${panel} h3, ${panel} select`).count(), 0);
    // One tab stop for the whole figure (roving tabindex).
    assert.equal(await page.locator(`${panel} svg [tabindex="0"]`).count(), 1);
    assert.match(await page.locator("#title-fields").getAttribute("href"), /^felder\.html\?merkmal=Verlag/);

    for (const size of [
      { width: 1366, height: 768 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(size);
      await page.waitForTimeout(200);
      const result = await fits(page);
      assert.equal(result.scrolls, false, "document scrolls at " + size.width);
      assert.deepEqual(result.overflowing, [], "region needs scrolling at " + size.width);
    }

    // Changing the field in the filter column redraws the panel for that field.
    await page.locator('.filter-name select[aria-label="Feld wählen"]').selectOption("Ort");
    assert.match(await figure(page, "fields"), /^Ort auf /);
    const ortLabels = await page.locator(`${panel} .fields-flow`).evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")));
    assert(ortLabels.every((label) => label.includes("Ort")), "bands still describe the old field");
    assert.match(await page.locator("#title-fields").getAttribute("href"), /merkmal=Ort/);

    // A filter criterion changes the panel's number.
    const before = number(await figure(page, "fields"));
    await page.locator("#f-abgleich-1").click();
    const typed = number(await figure(page, "fields"));
    assert.notEqual(typed, before);
    assert(typed < before);

    // Loss rule: no publication on a page function without a publication layer
    // is expected, drawn quietly and never as a loss.
    const expected = await page
      .locator(`${panel} .fields-flow`)
      .evaluateAll((els) =>
        els
          .filter((e) => / nach nicht exportiert, Seitenart/.test(e.getAttribute("aria-label")))
          .map((e) => e.getAttribute("class")),
      );
    assert(expected.length > 0, "no band into the expected state");
    assert(expected.every((c) => !c.includes("is-loss")), "an expected outcome is drawn as a loss");
    assert(expected.some((c) => c.includes("is-expected")));
    assert(
      (await page.locator(`${panel} .fields-label.is-loss`, { hasText: "nicht exportiert" }).count()) === 0,
    );
    // An LLM value that reaches the TEI unchanged stays hatched in the TEI node.
    assert((await page.locator(`${panel} .fields-bar[style*="fields-hatch-llm"]`).count()) > 0);

    // A node of the panel sets a criterion the filter column lists, and it narrows Bestand.
    const holdingsBefore = await figure(page, "holdings");
    const node = page.locator(`${panel} .fields-node[aria-label^="Ort: Seitenart ohne Publikation"]`);
    await node.click();
    assert.equal(await node.getAttribute("aria-pressed"), "true");
    assert.match(await page.locator("#criteria").innerText(), /TEI Ort: Seitenart ohne Publikation/);
    const holdingsAfter = await figure(page, "holdings");
    assert.notEqual(holdingsAfter, holdingsBefore);
    // Print objects have no TEI route of a Wiki field, so the criterion leaves none.
    assert.match(holdingsAfter, /, 0 Druckobjekte$/);
    assert.match(page.url(), /k=tei-ort%3A4|k=tei-ort:4/);

    // A band chooses its origin and its TEI state together, by keyboard as well.
    const band = page.locator(`${panel} .fields-flow.is-loss`).first();
    const bandLabel = await band.getAttribute("aria-label");
    await band.focus();
    await page.keyboard.press("Enter");
    assert.match(await page.locator("#criteria").innerText(), /Ort: /);
    assert.equal(
      await page.locator(`${panel} .fields-flow[aria-label="${bandLabel}"]`).getAttribute("aria-pressed"),
      "true",
    );
    // Arrow keys move the single tab stop.
    const focusedBefore = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
    await page.keyboard.press("ArrowLeft");
    const focusedAfter = await page.evaluate(() => document.activeElement.getAttribute("aria-label"));
    assert.notEqual(focusedAfter, focusedBefore);
    assert.equal(await page.locator(`${panel} svg [tabindex="0"]`).count(), 1);

    // The switch hides the pages without a value and is kept in the URL.
    const criteria = await page.locator("#criteria button").allTextContents();
    const figureCriteria = await figure(page, "fields");
    await page.locator(`${panel} .fields-toggle`).click();
    assert.equal(await page.locator(`${panel} .fields-toggle`).getAttribute("aria-pressed"), "true");
    assert.equal(new URL(page.url()).searchParams.get("werte"), "1");
    assert.equal(await page.locator(`${panel} .fields-flow.is-gap`).count(), 0);
    assert.match(await figure(page, "fields"), /^Ort mit Wert auf /);
    assert.match(await page.locator("#title-fields").getAttribute("href"), /werte=1/);
    const toggled = await figure(page, "fields");

    // The state survives a reload.
    await page.reload();
    await ready(page);
    assert.equal(await figure(page, "fields"), toggled);
    // Registered dimensions are restored after the built-in ones, so the chips may change order.
    assert.deepEqual((await page.locator("#criteria button").allTextContents()).sort(), [...criteria].sort());
    assert.equal(await page.locator(`${panel} .fields-toggle`).getAttribute("aria-pressed"), "true");
    assert.notEqual(toggled, figureCriteria);
    const crowded = await fits(page);
    assert.equal(crowded.scrolls, false);
    assert.deepEqual(crowded.overflowing, [], "region needs scrolling with criteria");

    // A selection of print objects only: the panel says so quietly.
    await page.goto(base + "?k=quelle:1");
    await page.locator("#dash:not([hidden])").waitFor();
    await page.locator(`${panel} .fields-note:not(:empty)`).waitFor();
    assert.equal(await page.locator(`${panel} .fields-note`).innerText(), "Druckobjekte haben keinen Feldweg.");
    assert.match(await figure(page, "fields"), /auf 0 Wiki-Seiten$/);

    assert.deepEqual(errors, []);
    console.log("fields panel smoke ok");
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
