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
    // The former overview page forwards to the dashboard; its views live on
    // felder.html, whose smoke test checks every old address.
    await page.goto(base);
    await page.waitForURL((url) => url.pathname.endsWith("/dashboard.html"));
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
    // Holdings page: it shares the filter column and the selection core of the
    // dashboard; criteria combine and every count keeps the sources apart.
    const size = () => page.locator("#holdings-size").textContent();
    await page.goto(base + "bestand.html");
    await page.locator("#filter-dims .filter-row").first().waitFor();
    assert.match(await size(), /^Auswahl: 4\.758 Wiki-Seiten, /);
    await page.locator("#f-abgleich-2").click();
    await page.locator("#f-abgleich-3").press("Enter");
    assert.match(await page.locator("#criteria").innerText(), /Mehrere Ziele oder/);
    assert.match(await size(), /^Auswahl: 747 Wiki-Seiten, /);
    assert.equal(await page.locator("#f-abgleich-2").getAttribute("aria-pressed"), "true");
    assert(await page.locator("#compact-label").isVisible());
    await page.locator("#tint").selectOption("zeit");
    await page.locator("#arrange-farbe").click();
    await page.locator("#compact").check();
    // The colouring keeps its rows in the filter column and marks them with its colours.
    assert(await page.locator('.filter-dim.is-swatched [data-key="zeit"]').first().isVisible());
    const state = new URL(page.url()).searchParams;
    assert.equal(state.get("farbe"), "zeit");
    assert.equal(state.get("ordnung"), "farbe");
    assert.equal(state.get("auswahl"), "zusammen");
    assert.equal(state.get("k"), "abgleich:2.3");
    await page.reload();
    await page.locator("#filter-dims .filter-row").first().waitFor();
    assert.equal(await page.locator("#tint").inputValue(), "zeit");
    assert.match(await size(), /^Auswahl: 747 Wiki-Seiten, /);
    await page.locator("#holdings-map").focus();
    await page.keyboard.press("ArrowRight");
    await page.locator("#unit-text mark").first().waitFor();
    assert.match(new URL(page.url()).searchParams.get("einheit"), /^w\d+$/);

    // The same address gives the same selection on both pages.
    const address = "?k=typ:2.3&k=zeit:1.2&k=abgleich:0";
    await page.goto(base + "bestand.html" + address);
    await page.locator("#filter-dims .filter-row").first().waitFor();
    const onHoldings = await size();
    await page.goto(base + "dashboard.html" + address);
    await page.locator('[data-panel="holdings"] .holdings-seg').first().waitFor();
    assert.equal(
      onHoldings,
      "Auswahl: " + (await page.locator('[data-panel="holdings"] .panel-figure').innerText()),
    );
    assert.equal(await page.locator("#criteria button").count(), 3);

    // The unit detail draws the timeline of a page's publications.
    await page.goto(base + "bestand.html?einheit=w3");
    await page.locator("#unit-links .timeline .mark").first().waitFor();
    assert.match(await page.locator("#unit-title").innerText(), /^Amok/);
    const timeline = page.locator("#unit-links .timeline");
    assert.equal(await timeline.locator(".pub").count(), 5);
    const arc = timeline.locator('.share[data-print="I/A/1#1"]');
    assert.equal(await arc.count(), 1);
    assert.deepEqual(
      [await arc.getAttribute("data-from"), await arc.getAttribute("data-to")],
      ["3-1950-a", "3-1956-a"],
    );
    assert.equal(await page.locator("#unit-text .in-slice").count(), 0);
    await timeline.locator('.mark[data-key="3-1956-a"]').click();
    assert((await page.locator("#unit-text .in-slice").count()) > 0);
    const proposals = page.locator("#unit-links .mark-detail li");
    assert((await proposals.count()) > 0);
    await page.locator("#unit-links .mark-detail button", { hasText: "Hauptband A 1" }).click();
    await page.getByText(/PDF-Seite/).waitFor();
    assert.equal(new URL(page.url()).searchParams.get("einheit"), "pI/A/1#1");
    assert.equal(await page.locator(".links div:first-child button").count(), 2);
    await page.locator("#holdings-search").fill("schachnovelle");
    await page.locator("#holdings-hits button").first().waitFor();

    // The list sorts by publications and by span of years, with the strip in the row.
    await page.goto(base + "bestand.html?k=quelle:0&k=gliederung:1");
    await page.locator(".unit-list:not([hidden]) tbody tr").first().waitFor();
    await page.locator("#list-sort").selectOption("publikationen");
    await page.locator(".unit-list .list-pubs .strip").first().waitFor();
    assert.equal(new URL(page.url()).searchParams.get("sortierung"), "publikationen");
    const pubs = (await page.locator(".unit-list .list-pubs > span").allTextContents()).map((n) =>
      Number(n.replace(/\./g, "")),
    );
    assert(pubs.length > 2);
    assert.deepEqual(pubs, [...pubs].sort((a, b) => b - a));
    const works = await page.evaluate(() => fetch("works.json").then((r) => r.json()));
    const hubs = works.pages.filter((p) => p.kind === "work-hub").map((p) => p.pubs);
    assert.equal(pubs[0], Math.max(...hubs));
    await page.locator("#list-sort").selectOption("spanne");
    assert.equal(new URL(page.url()).searchParams.get("sortierung"), "spanne");

    await page.goto(base + "bestand.html?k=quelle:0&k=zeit:0&k=feld-Sprache:0");
    await page.locator("#filter-dims .filter-row").first().waitFor();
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
