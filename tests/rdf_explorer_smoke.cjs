// Run against the local RDF explorer. PLAYWRIGHT_DIR follows the workbench smoke-test convention.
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
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const base = "http://127.0.0.1:8774/";
    await page.goto(base + "?page=529&read=Verlag");
    const field = page.locator('.field-row[data-field="Verlag"]');
    await field.locator("mark").waitFor();
    assert.equal(await field.locator("mark").textContent(), "Monokkel");
    await page.locator("#overviewToggle").click();
    await page
      .locator('#matrix [data-kind="edition-page"][data-field="Verlag"]')
      .click();
    await page.locator("#search").fill("Monokkel");
    await page.locator('#results [data-page="529"]').click();
    await page.locator('.field-row[data-field="Ort"] > summary').click();
    assert.match(
      await page
        .locator('.field-row[data-field="Ort"] blockquote')
        .textContent(),
      /Tallinn/,
    );
    await page.locator(".print-match > summary").click();
    assert.equal(await page.locator(".witness-pair mark").count(), 2);
    await page.setViewportSize({ width: 360, height: 740 });
    await page.locator("#back").click();
    assert.equal(await page.locator("#search").inputValue(), "Monokkel");
    await page.reload();
    await page.locator("#search").waitFor();
    assert.equal(await page.locator("#search").inputValue(), "Monokkel");
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
    await page.goto(base + "?view=merge&group=many&q=I%2FA%2F1%231");
    await page.locator("#mergeRows button").first().click();
    assert.equal(await page.locator("#comparison article").count(), 2);
    await page.reload();
    await page.locator("#comparison article").first().waitFor();
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
