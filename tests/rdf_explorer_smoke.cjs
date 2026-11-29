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
    // The key at the map names the colouring's categories; the filter column
    // leaves that dimension out rather than repeat it.
    assert.match(await page.locator("#holdings-legend").innerText(), /1920–1949/);
    assert(await page.locator("#filter-rows-zeit").isHidden());
    const state = new URL(page.url()).searchParams;
    assert.equal(state.get("farbe"), "zeit");
    assert.equal(state.get("ordnung"), "farbe");
    assert.equal(state.get("auswahl"), "zusammen");
    assert.equal(state.get("k"), "abgleich:2.3");
    await page.reload();
    await page.locator("#filter-dims .filter-row").first().waitFor();
    assert.equal(await page.locator("#tint").inputValue(), "zeit");
    assert.match(await size(), /^Auswahl: 747 Wiki-Seiten, /);
    // By keyboard: Enter opens the source, Enter its first part (here a
    // colour, because the cells stand by colour), an arrow key a unit.
    await page.locator("#holdings-map").focus();
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "0");
    await page.keyboard.press("Enter");
    assert.match(new URL(page.url()).searchParams.get("zoom"), /^0\.\d$/);
    await page.keyboard.press("ArrowRight");
    await page.locator("#unit-text mark").first().waitFor();
    assert.match(new URL(page.url()).searchParams.get("einheit"), /^w\d+$/);
    // Zooming set no criterion.
    assert.equal(new URL(page.url()).searchParams.get("k"), "abgleich:2.3");

    // Zoom: the map opens a source and a section; the cells of a section are
    // readable entries, the path in the title line and the back button return.
    const map = page.locator("#holdings-map");
    const drawing = () => map.evaluate((canvas) => canvas.drawing());
    const level = async () => (await drawing()).level;
    const clickLabel = async (text) => {
      const label = (await drawing()).labels.find((l) => l.zooms && l.text === text);
      assert(label, "no label " + text);
      await map.click({ position: { x: label.x + 4, y: label.y - 4 } });
    };
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto(base + "bestand.html");
    await page.locator("#filter-dims .filter-row").first().waitFor();
    assert.equal(await level(), 0);
    // The filter column fits a stated height at rest: one line per dimension.
    const column = await page.evaluate(
      () => document.querySelector("#filter-dims").getBoundingClientRect().bottom - document.querySelector(".filters").getBoundingClientRect().top,
    );
    assert(column <= 240, "filter column at rest: " + column);
    // The key names the categories of the colouring and highlights them on hover.
    const key = await page.locator("#holdings-legend .key-item").allTextContents();
    assert(key.includes("Sekundärliteratur") && key.includes("Buchausgabe"), key.join());
    const book = page.locator("#holdings-legend .key-item", { hasText: "Buchausgabe" });
    const bookCat = Number(await book.getAttribute("data-cat"));
    const other = (await drawing()).cells.find((c) => c.cat !== bookCat);
    const pixel = () =>
      map.evaluate(
        (canvas, c) => {
          const ratio = canvas.width / canvas.clientWidth;
          return [...canvas.getContext("2d").getImageData(Math.round((c.x + 0.5) * ratio), Math.round((c.y + 0.5) * ratio), 1, 1).data];
        },
        other,
      );
    const before = await pixel();
    await book.hover();
    assert.equal((await drawing()).hot, bookCat);
    assert.notDeepEqual(await pixel(), before, "the hover dims the other categories");
    await page.mouse.move(5, 5);
    assert.equal((await drawing()).hot, null);
    // A click on the name of a source opens it.
    await clickLabel("Hauptband");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1");
    assert.equal(await level(), 1);
    assert.equal(await page.locator('#crumbs [aria-current="location"]').innerText(), "Hauptband");
    assert(!(await page.locator("#holdings-legend").innerText()).includes("Sekundärliteratur"));
    // A click on the name of a section opens its first page of entries.
    await clickLabel("F Fiction");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1.F");
    assert.equal(await page.locator('#crumbs [aria-current="location"]').innerText(), "F Fiction");
    assert.match(await page.locator("#crumbs").innerText(), /Hauptband/);
    let deep = await drawing();
    assert.equal(deep.level, 2);
    assert(deep.cells.length > 20 && deep.cells.length <= 60);
    assert(deep.cells.every((c) => c.w >= 150 && c.h >= 36 && c.lines[0] && c.lines[1]), "cells too small for text");
    assert(deep.cells.some((c) => /^F \d+/.test(c.lines[0])), "no address of section F");
    assert(deep.cells.every((c) => c.key.startsWith("pI/F/")));
    // The criteria stay untouched by the zoom.
    assert.equal(new URL(page.url()).searchParams.get("k"), null);
    // The next page by keyboard replaces the entry, the back button walks the zoom.
    await map.focus();
    await page.keyboard.press("PageDown");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1.F.2");
    await page.goBack();
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1");
    assert.equal(await level(), 1);
    await page.goBack();
    assert.equal(new URL(page.url()).searchParams.get("zoom"), null);
    assert.equal(await level(), 0);
    assert(await page.locator("#crumbs").isHidden());
    // The keyboard zooms as well: an arrow key chooses the source, Enter opens it.
    await map.focus();
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1");
    await page.keyboard.press("ArrowRight");
    await page.keyboard.press("Enter");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1.B");
    await page.keyboard.press("Escape");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1");
    // The path in the title line returns to the whole stock.
    await page.locator("#crumb-root a").click();
    assert.equal(await level(), 0);
    // A pinch or a wheel with the control key zooms into the block under the pointer.
    const hauptband = (await drawing()).regions.find((r) => r.name === "Hauptband").rects[0];
    const box = await map.boundingBox();
    await page.mouse.move(box.x + hauptband[0] + hauptband[2] / 2, box.y + hauptband[1] + hauptband[3] / 2);
    await page.keyboard.down("Control");
    await page.mouse.wheel(0, -120);
    await page.keyboard.up("Control");
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1");
    // The zoom survives a reload, and at the deepest level a cell opens the unit.
    await page.goto(base + "bestand.html?zoom=1.F.2");
    await page.locator("#filter-dims .filter-row").first().waitFor();
    await page.reload();
    await page.locator("#filter-dims .filter-row").first().waitFor();
    deep = await drawing();
    assert.equal(deep.level, 2);
    assert.match(await page.locator("#crumbs").innerText(), /Blatt 2 von \d+/);
    const cell = deep.cells.find((c) => c.lines[1] !== "ohne gelesenen Titel") || deep.cells[0];
    await map.click({ position: { x: cell.x + cell.w / 2, y: cell.y + cell.h / 2 } });
    await page.locator("#unit:not([hidden]) #unit-text").waitFor();
    assert.equal(new URL(page.url()).searchParams.get("einheit"), cell.key);
    assert.equal(new URL(page.url()).searchParams.get("zoom"), "1.F.2");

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
