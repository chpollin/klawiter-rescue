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
    let concordanceRequests = 0;
    page.on("request", (r) => {
      if (new URL(r.url()).pathname === "/concordance.json")
        concordanceRequests++;
    });
    page.on("pageerror", (error) => errors.push(error.message));
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8774/";
    await page.goto(base);
    await page.locator("#coverage tbody").waitFor();
    await page.locator("#date-matrix tbody").waitFor();
    assert.equal(await page.locator("#date-matrix tbody tr").count(), 4);
    await page.locator("#period-A1-3").press("Enter");
    assert.equal(await page.locator("#comparison-period").inputValue(), "3");
    assert.equal(await page.locator("#comparison-source").inputValue(), "A1");
    assert.match(await page.locator("#source-cohort").innerText(), /465/);
    await page.locator("#comparison-date-scale").selectOption("count");
    assert.equal(await page.locator("#period-A1-3").innerText(), "465");
    await page.reload();
    await page.locator("#date-matrix tbody").waitFor();
    await page.locator("#coverage tbody").waitFor();
    assert.equal(
      await page.locator("#comparison-date-scale").inputValue(),
      "count",
    );
    assert.equal(await page.locator("#comparison-source").inputValue(), "A1");
    await page.locator("#comparison-period").selectOption("all");
    await page.locator("#combination-results tbody").waitFor();
    assert.equal(await page.locator("#charts details").count(), 0);
    assert.equal(await page.locator("#reach button").count(), 5);
    await page.locator("#reach-work-hub").click();
    assert.match(
      await page.locator("#selection").innerText(),
      /Werkübersichten/,
    );
    await page.locator("#reach-edition-page").click();
    const population = await page.locator("#population").innerText();
    await page.locator("#match-many").press("Enter");
    assert.notEqual(await page.locator("#population").innerText(), population);
    assert.equal(
      await page.locator("#match-many").getAttribute("aria-pressed"),
      "true",
    );
    assert.match(
      await page.locator("#population").innerText(),
      /von .* Wiki-Seiten/,
    );
    const combined = await page.locator("#combination-scope").innerText();
    await page.locator("#combination-filter").selectOption("without");
    assert.notEqual(
      await page.locator("#combination-scope").innerText(),
      combined,
    );
    assert(
      (
        await page
          .locator("#combination-results tbody td.selected-field")
          .allTextContents()
      ).every((label) => label === "·"),
    );
    await page.reload();
    await page.locator("#combination-results tbody").waitFor();
    assert.equal(
      await page.locator("#combination-filter").inputValue(),
      "without",
    );
    await page.locator("#cell-edition-page-1").click();
    assert.match(await page.locator("#selection").innerText(), /Sprache/);
    await page.locator("#scale").selectOption("share");
    await page.reload();
    await page.locator("#coverage tbody").waitFor();
    assert.equal(await page.locator("#scale").inputValue(), "share");
    await page.locator("#reset").click();
    assert.equal(await page.locator("#population").innerText(), population);
    await page.setViewportSize({ width: 360, height: 740 });
    assert.equal(await page.locator("#coverage td:visible").count(), 5);
    await page.locator("#mobile-field").selectOption("Sprache");
    assert.match(await page.locator("#selection").innerText(), /Sprache/);
    await page.locator("#full-matrix").check();
    assert.equal(await page.locator("#coverage td:visible").count(), 30);
    await page.locator("#scale").selectOption("share");
    assert.match(await page.locator(".axis-labels").innerText(), /100 %/);
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(base + "?page=529&read=Verlag");
    const field = page.locator('.field-row[data-field="Verlag"]');
    await field.locator("mark").waitFor();
    assert.equal(await field.locator("mark").textContent(), "Monokkel");
    const journal = page.locator("#journal");
    await journal.locator("summary").click();
    await page.locator("#memo").fill("Verlagslesung prüfen");
    const place = page.locator('.field-row[data-field="Ort"] > summary');
    await place.click();
    await journal.locator("summary").click();
    assert.equal(await page.locator("#memo").inputValue(), "");
    await field.locator("summary").first().click();
    await journal.locator("summary").click();
    assert.equal(
      await page.locator("#memo").inputValue(),
      "Verlagslesung prüfen",
    );
    await page.reload();
    await journal.locator("summary").click();
    assert.equal(
      await page.locator("#memo").inputValue(),
      "Verlagslesung prüfen",
    );
    await page
      .locator("#note button[type=submit], #note button:not([type])")
      .click();
    assert.match(
      await page.locator("#notes").innerText(),
      /Verlagslesung prüfen/,
    );
    assert.equal(await page.locator("#memo").inputValue(), "");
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
    assert.equal(concordanceRequests, 0);
    await page.locator(".print-match > summary").click();
    const proposal = page.locator(".print-match [data-claim]").first();
    await proposal.locator("summary").click();
    assert.equal(concordanceRequests, 1);
    await proposal.locator("textarea").fill("Drucklesung prüfen");
    await page.reload();
    await page.locator(".print-match > summary").click();
    await proposal.locator("summary").click();
    assert.equal(
      await proposal.locator("textarea").inputValue(),
      "Drucklesung prüfen",
    );
    await proposal.getByText("Beobachtung speichern").click();
    const downloaded = page.waitForEvent("download");
    await proposal.getByText("Notizen als JSON").click();
    const saved = JSON.parse(
      await require("node:fs/promises").readFile(
        await (await downloaded).path(),
        "utf8",
      ),
    );
    assert.equal(saved.length, 2);
    assert.equal(saved.filter((n) => n.proposal && !n.property).length, 1);
    assert.equal(saved.filter((n) => n.property && !n.proposal).length, 1);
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
    await page.goto(base + "?view=merge&print=absent");
    await page.getByText(/Verlinkter Druckbeleg hier nicht gefunden/).waitFor();
    assert(await page.locator("#comparison").isHidden());
    assert.equal(new URL(page.url()).searchParams.get("print"), "absent");
    await page.goto(base + "?page=absent");
    await page.getByText(/Verlinkter Eintrag hier nicht gefunden/).waitFor();
    assert(await page.locator("#detail").isHidden());
    await page.locator("#search").fill("529");
    assert.equal(
      await page.locator("#results button").first().getAttribute("data-page"),
      "529",
    );
    // Holdings page: criteria combine, counts stay per source, a unit opens its text.
    await page.goto(base + "bestand.html");
    await page.locator("#facets table").first().waitFor();
    const sourceRow = page.locator("#quelle-0").locator("xpath=ancestor::tr");
    assert.equal(await sourceRow.locator("td").first().innerText(), "4.758");
    await page.locator("#abgleich-2").click();
    await page.locator("#abgleich-3").press("Enter");
    assert.match(await page.locator("#criteria").innerText(), /Mehrere Ziele oder/);
    assert.equal(await sourceRow.locator("td").first().innerText(), "747");
    assert.equal(await page.locator("#abgleich-2").getAttribute("aria-pressed"), "true");
    assert(await page.locator("#compact-label").isVisible());
    await page.locator("#tint").selectOption("zeit");
    await page.locator("#arrange-farbe").click();
    await page.locator("#compact").check();
    const state = new URL(page.url()).searchParams;
    assert.equal(state.get("farbe"), "zeit");
    assert.equal(state.get("ordnung"), "farbe");
    assert.equal(state.get("auswahl"), "zusammen");
    assert.equal(state.get("k"), "abgleich:2.3");
    await page.reload();
    await page.locator("#facets table").first().waitFor();
    assert.equal(await page.locator("#tint").inputValue(), "zeit");
    assert.equal(await sourceRow.locator("td").first().innerText(), "747");
    await page.locator("#holdings-map").focus();
    await page.keyboard.press("ArrowRight");
    await page.locator("#unit-text mark").first().waitFor();
    assert.match(new URL(page.url()).searchParams.get("einheit"), /^w\d+$/);
    await page.goto(base + "bestand.html?einheit=w3");
    await page.locator("#unit-text mark").first().waitFor();
    assert.match(await page.locator("#unit-title").innerText(), /^Amok/);
    assert.equal(await page.locator(".links div:first-child button").count(), 5);
    assert(
      (await page.locator('.links [data-key="I/A/1#1"]').count()) === 1 &&
        (await page.locator(".links line").count()) >= 2,
    );
    await page.locator('.links [data-key="klawiter:publication/3-1956-a"]').click();
    assert((await page.locator("#unit-text .in-slice").count()) > 0);
    await page.locator('.links [data-key="I/A/1#1"]').click();
    await page.getByText(/PDF-Seite/).waitFor();
    assert.equal(new URL(page.url()).searchParams.get("einheit"), "pI/A/1#1");
    assert.equal(await page.locator(".links div:first-child button").count(), 2);
    await page.locator("#holdings-search").fill("schachnovelle");
    await page.locator("#holdings-hits button").first().waitFor();
    await page.goto(base + "bestand.html?k=quelle:0&k=zeit:0&k=feld-Sprache:0");
    await page.locator("#facets table").first().waitFor();
    assert.equal(await page.locator("#criteria button").count(), 3);
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(base + "bestand.html?k=abgleich:2.3&einheit=w3");
    await page.locator("#unit-text mark").first().waitFor();
    assert.equal(
      await page.evaluate(
        () =>
          document.documentElement.scrollWidth -
          document.documentElement.clientWidth,
      ),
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
