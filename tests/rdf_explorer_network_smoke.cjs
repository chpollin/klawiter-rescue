// Browser check of the proposal network page. PLAYWRIGHT_DIR and
// PLAYWRIGHT_CHANNEL follow tests/rdf_explorer_smoke.cjs; EXPLORER_URL names
// the running explorer.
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
    const page = await browser.newPage({
      viewport: { width: 1280, height: 800 },
    });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8781/";
    await page.goto(base + "netz.html");
    await page.locator("#net-matrix tbody tr").first().waitFor();
    const data = await page.evaluate(() =>
      fetch("network.json").then((r) => r.json()),
    );
    assert.equal(await page.locator("#net-matrix tbody tr").count(), 5);

    // Every unit: the row totals add up to the grand total of that unit alone.
    const totals = {
      komponenten: data.components.length,
      druckobjekte: data.print.id.length,
      ziele: data.targets.iri.length,
    };
    // The first figure of a text, with German thousands separators.
    const number = (text) => Number(/[\d.]+/.exec(text)[0].replace(/\./g, ""));
    for (const [unit, expected] of Object.entries(totals)) {
      await page.locator("#net-unit").selectOption(unit);
      const rows = await page.locator("#net-matrix .net-total").allInnerTexts();
      assert.equal(rows.map(number).reduce((a, b) => a + b, 0), expected);
      const grand = await page
        .locator("#net-matrix tfoot td")
        .last()
        .innerText();
      assert.equal(number(grand), expected);
    }
    await page.locator("#net-unit").selectOption("komponenten");

    // A cell selects its class, and the state comes back from the URL.
    const cell = page.locator(".net-cell").first();
    const id = await cell.getAttribute("id");
    const listed = number(await cell.innerText());
    await cell.click();
    const url = new URL(page.url());
    assert(url.searchParams.has("form") && url.searchParams.has("ziele"));
    assert.equal(
      number(await page.locator("#net-list-title").innerText()),
      listed,
    );
    await page.reload();
    await page.locator("#" + id).waitFor();
    assert.equal(
      await page.locator("#" + id).getAttribute("aria-current"),
      "true",
    );

    // Amok: one print object proposed for two publications of page 3.
    await page.goto(base + "netz.html?komponente=I%2FA%2F1%231");
    await page.locator("#net-component-title").waitFor();
    assert.match(await page.locator("#net-component-title").innerText(), /Amok/);
    const amok = page.locator(
      `.net-node[data-key="p${data.print.id.indexOf("I/A/1#1")}"]`,
    );
    assert.equal(
      await amok.getAttribute("href"),
      "bestand.html?einheit=pI%2FA%2F1%231",
    );
    await amok.focus();
    const caption = await page.locator("#net-focus").innerText();
    assert.match(caption, /1950/);
    assert.match(caption, /1956/);
    assert.equal(await page.locator(".net-middle path.on").count(), 2);
    const dash = await page
      .locator(".net-middle path")
      .first()
      .evaluate((el) => getComputedStyle(el).strokeDasharray);
    assert.notEqual(dash, "none");
    assert.equal(
      await page.locator(".net-page").first().locator("li").count(),
      5,
    );
    for (const href of await page
      .locator(".net-drawing a.net-node, .net-page-head a")
      .evaluateAll((links) => links.map((a) => a.getAttribute("href"))))
      assert.match(href, /^bestand\.html\?einheit=[wp]/);

    // The largest component opens page by page.
    await page.goto(base + "netz.html");
    await page.locator("#net-components a").first().click();
    await page.locator("#net-large").waitFor();
    const shown = await page.locator("#net-shown").innerText();
    assert.match(shown, /^1 von /);
    const option = await page
      .locator("#net-expand option")
      .nth(1)
      .getAttribute("value");
    await page.locator("#net-expand").selectOption(option);
    assert.match(await page.locator("#net-shown").innerText(), /^2 von /);
    assert.equal(
      new URL(page.url()).searchParams.get("seiten").split(".").length,
      2,
    );
    await page.reload();
    await page.locator("#net-large").waitFor();
    assert.match(await page.locator("#net-shown").innerText(), /^2 von /);

    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(base + "netz.html?komponente=I%2FA%2F1%231");
    await page.locator("#net-component-title").waitFor();
    assert.equal(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      ),
      0,
    );
    assert.deepEqual(errors, []);
    console.log("network smoke ok");
  } finally {
    await browser.close();
  }
}
check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
