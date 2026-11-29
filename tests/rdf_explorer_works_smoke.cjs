// Run against the works page of the local RDF explorer. PLAYWRIGHT_DIR follows
// the workbench smoke-test convention, EXPLORER_URL names the running snapshot.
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
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8783/";
    await page.goto(new URL("werke.html?seite=3", base).href);
    await page.locator("#timeline .mark").first().waitFor();
    const data = await page.evaluate(() =>
      fetch("works.json").then((r) => r.json()),
    );
    const amok = data.detail[3];

    // One mark per publication, one ring per publication with a proposal.
    assert.equal(await page.locator("#timeline .pub").count(), amok.pubs.length);
    assert.equal(
      await page.locator("#timeline .ring").count(),
      amok.pubs.filter((p) => p.print.length).length,
    );
    const shared = data.print["I/A/1#1"].claims.filter((c) => c.page === 3);
    assert.equal(shared.length, 2);
    assert.equal(
      await page.locator('#timeline .share[data-print="I/A/1#1"]').count(),
      shared.length - 1,
    );

    await page.locator('#timeline .mark[data-key="3-1950-a"]').click();
    const detail = page.locator("#mark");
    assert.match(await detail.innerText(), /Hauptband A 1/);
    const link = detail.locator("a", { hasText: "Hauptband A 1" });
    assert.equal(
      new URL(await link.getAttribute("href"), base).searchParams.get("einheit"),
      "pI/A/1#1",
    );
    assert.equal(
      await page.locator('#timeline .share.active[data-print="I/A/1#1"]').count(),
      1,
    );
    await detail.getByRole("button", { name: "die Publikation 1956" }).first().click();
    assert.equal(new URL(page.url()).searchParams.get("marke"), "3-1956-a");

    // Keyboard: the left arrow steps back along the lane.
    await page.locator("#timeline").focus();
    await page.keyboard.press("ArrowLeft");
    assert.equal(new URL(page.url()).searchParams.get("marke"), "3-1950-a");
    await page.reload();
    await page.locator("#timeline .selected").waitFor();
    assert.match(await detail.innerText(), /^1950/);

    // Search, select a work hub and draw its translation statements apart.
    await page.locator("#works-search").fill("Ungeduld des Herzens (VIST)");
    await page.locator('#works-list button[data-id="54"]').click();
    assert.match(await page.locator("#work-title").innerText(), /Ungeduld/);
    assert.equal(
      await page.locator("#timeline .statement").count(),
      data.detail[54].statements.length,
    );
    assert.equal(
      await page.locator("#timeline .pub").count(),
      data.detail[54].pubs.length,
    );
    assert.equal(new URL(page.url()).searchParams.get("seite"), "54");

    // The print filter partitions the pages.
    const visible = () =>
      page.locator("#works-list li:not([hidden])").count();
    await page.locator("#works-search").fill("");
    await page.locator("#works-print").selectOption("mit");
    const withPrint = await visible();
    await page.locator("#works-print").selectOption("ohne");
    assert.equal(withPrint + (await visible()), data.pages.length);

    const text = await page.locator("body").innerText();
    assert.ok(!text.includes("·"), "no middle dot as a separator");
    assert.deepEqual(errors, []);
    console.log("works smoke ok");
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exit(1);
});
