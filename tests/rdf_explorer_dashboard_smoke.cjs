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
  await page.locator('[data-panel="holdings"] .holdings-seg').first().waitFor();
  await page.locator('[data-panel="time"] .time-bar').first().waitFor({ state: "attached" });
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
    // At rest the filter column is one line per dimension and fits a stated height.
    const column = await page.evaluate(
      () => document.querySelector("#filter-dims").getBoundingClientRect().bottom - document.querySelector(".filters").getBoundingClientRect().top,
    );
    assert(column <= 120, "filter column at rest: " + column);
    assert.equal(await page.locator(".filter-dim.is-open").count(), 0);
    // Every category stays a switch in its line; choosing one opens the line, and it stays open while in use.
    await page.locator("#f-abgleich-1").click();
    assert.equal(await page.locator("#filter-abgleich").getAttribute("aria-expanded"), "true");
    assert.equal(await page.locator("#filter-abgleich").getAttribute("aria-disabled"), "true");
    await page.locator("#filter-abgleich").click({ force: true });
    assert.equal(await page.locator("#filter-abgleich").getAttribute("aria-expanded"), "true");
    await page.locator("#f-abgleich-1").press("Enter");
    assert.equal(await page.locator("#filter-abgleich").getAttribute("aria-expanded"), "false");
    // A line opens and closes by its name; its switches are one tab stop with arrow keys.
    await page.locator("#filter-seite").click();
    assert(await page.locator("#filter-rows-seite .filter-label").first().isVisible());
    await page.locator("#filter-rows-seite [tabindex='0']").focus();
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Space");
    assert.match(await page.locator("#criteria").innerText(), /Seitenfunktion: Werkübersichten/);
    await page.locator("#criteria button").first().click();
    await page.locator("#filter-seite").click();
    assert.equal(await page.locator(".filter-dim.is-open").count(), 0);

    // A segment of the Bestand panel narrows both panels.
    const holdingsBefore = await figure(page, "holdings");
    const timeBefore = await figure(page, "time");
    const essaySegment = '[data-panel="holdings"] .holdings-seg[aria-label^="Essay, Wiki-Seiten"]';
    await page.locator(essaySegment).click();
    assert.equal(await page.locator(essaySegment).getAttribute("aria-pressed"), "true");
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
    assert.equal(await page.locator(essaySegment).getAttribute("aria-pressed"), "true");
    assert.match(await page.locator("#criteria").innerText(), /Zeitraum: 1920–1949/);

    // Keyboard on the Zeit chart: Enter on the focused bar releases both again.
    await page.locator('[data-panel="time"] .time-item[aria-label="Wiki-Seiten, 1920–1949"]').focus();
    await page.keyboard.press("Enter");
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Zeitraum/);
    await page.locator("#criteria-clear").waitFor({ state: "hidden" });
    await page.locator("#criteria button").first().click();
    assert.equal(await page.locator("#criteria button").count(), 0);

    // Bestand: one column per source, each its own 100 %, the Wiki column apart.
    const columns = await page.locator('[data-panel="holdings"] .holdings-seg').evaluateAll((gs) => {
      const by = new Map();
      for (const g of gs) {
        const r = g.querySelector(".holdings-rest").getBBox();
        const key = Math.round(r.x);
        const [top, bottom] = by.get(key) || [Infinity, -Infinity];
        by.set(key, [Math.min(top, r.y), Math.max(bottom, r.y + r.height)]);
      }
      return [...by].sort((a, b) => a[0] - b[0]);
    });
    assert.equal(columns.length, 4, "one column per source");
    const heights = columns.map(([, [top, bottom]]) => bottom - top);
    assert(Math.max(...heights) - Math.min(...heights) < 3, "columns of equal height: " + heights);
    const lefts = columns.map(([x]) => x);
    assert(lefts[1] - lefts[0] > lefts[2] - lefts[1] + 10, "the Wiki column stands apart");
    assert((await page.locator('[data-panel="holdings"] .holdings-label').count()) > 0, "segments carry names");
    // A segment narrows every panel by its category; it opens no unit.
    const essay = page.locator('[data-panel="holdings"] .holdings-seg[aria-label^="Essay, Wiki-Seiten"]');
    await essay.click();
    assert.match(await page.locator("#criteria").innerText(), /Typ: Essay/);
    assert.equal(await essay.getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator("#unit-dialog").evaluate((d) => d.open), false);
    assert.match(await figure(page, "holdings"), /, 0 Druckobjekte$/);
    // The filter column leaves out the rows of the colouring the panel shows.
    assert.equal(await page.locator("#f-typ-2").isVisible(), false);
    // By keyboard: Enter on the focused segment releases the category again.
    await essay.focus();
    await page.keyboard.press("Enter");
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Typ/);
    await page.keyboard.press("ArrowDown");
    assert.match(await page.evaluate(() => document.activeElement.getAttribute("aria-label")), /, Wiki-Seiten/);
    // Single units open on bestand.html, which the panel title links with the criteria.
    assert.match(await page.locator("#title-holdings").getAttribute("href"), /^bestand\.html/);

    // Many criteria fold into one line; the screen holds at both sizes.
    await page.goto(base + "?k=typ:6.7.8.9.10&k=abgleich:0.1.2&k=zeit:1.2.3&k=quelle:1.2.3&k=feld-Verlag:0.2");
    await ready(page);
    for (const size of [
      { width: 1366, height: 768 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(size);
      await page.waitForTimeout(200);
      const result = await fits(page);
      assert.equal(result.scrolls, false, "document scrolls with many criteria at " + size.width + ": " + result.height);
      assert.deepEqual(result.overflowing, []);
      assert(result.filtersBottom <= size.height);
    }
    const more = page.locator("#criteria-more");
    assert.equal(await more.innerText(), "5 Kriterien");
    assert.equal(await page.locator("#criteria button").first().isVisible(), false);
    await more.click();
    assert.equal(await more.getAttribute("aria-expanded"), "true");
    assert.equal(await page.locator("#criteria button").count(), 5);
    assert(await page.locator("#criteria button").nth(4).isVisible());
    assert(await page.locator("#criteria-clear").isVisible());
    assert.equal((await fits(page)).scrolls, false, "the open list overlays the rows");
    await page.keyboard.press("Escape");
    assert.equal(await more.getAttribute("aria-expanded"), "false");
    assert.equal(await page.evaluate(() => document.activeElement.id), "criteria-more");
    await more.click();
    await page.locator("#criteria-clear").click();
    assert.equal(await page.locator("#criteria button").count(), 0);
    assert(await more.isHidden());

    // A unit in the URL opens with its marked source text and print links.
    await page.goto(base + "?einheit=w3");
    await ready(page);
    await page.locator("#unit-text mark").first().waitFor();
    assert.equal(await page.locator("#unit-title").innerText(), "Amok. Novellen einer Leidenschaft");
    assert((await page.locator("#unit-text mark").count()) > 0);
    // A Wiki page with publications shows their timeline beside its text.
    const timeline = page.locator("#unit-dialog .timeline");
    await timeline.locator(".mark").first().waitFor();
    assert.equal(await timeline.locator(".pub").count(), 5);
    const arc = timeline.locator('.share[data-print="I/A/1#1"]');
    assert.deepEqual(
      [await arc.getAttribute("data-from"), await arc.getAttribute("data-to")],
      ["3-1950-a", "3-1956-a"],
    );
    await timeline.locator('.mark[data-key="3-1950-a"]').click();
    assert((await page.locator("#unit-text .in-slice").count()) > 0);
    assert.match(await page.locator("#unit-dialog .mark-detail").innerText(), /Hauptband A 1/);
    assert.equal(await timeline.locator('.share.active[data-print="I/A/1#1"]').count(), 1);
    await timeline.focus();
    await page.keyboard.press("ArrowRight");
    assert.match(await page.locator("#unit-dialog .mark-detail").innerText(), /^1956/);
    // The dialog may scroll inside itself; the page behind it does not.
    const open = await fits(page);
    assert.equal(open.scrolls, false, "the page scrolls with the dialog open");
    await page.keyboard.press("Escape");
    assert.equal(await page.locator("#unit-dialog").evaluate((d) => d.open), false);

    // Narrow screen: the panels stack and nothing scrolls sideways.
    await page.setViewportSize({ width: 360, height: 740 });
    await page.goto(base);
    await ready(page);
    const narrow = await fits(page);
    assert(narrow.width <= 360, "horizontal scroll at 360 px: " + narrow.width);
    // Zeit keeps the category names on its axis at 360 px, without overlap or clipping.
    const axis = await page.locator('[data-panel="time"] svg').evaluate((svg) => {
      const width = svg.viewBox.baseVal.width;
      const boxes = [...svg.querySelectorAll('text[text-anchor="middle"]')].map((t) => [t.textContent, t.getBBox()]);
      let overlaps = 0;
      for (const [i, [, a]] of boxes.entries())
        for (const [, b] of boxes.slice(i + 1))
          if (Math.abs(a.y - b.y) < 2 && a.x < b.x + b.width && b.x < a.x + a.width) overlaps++;
      return { labels: boxes.map(([text]) => text), overlaps, outside: boxes.filter(([, b]) => b.x < 0 || b.x + b.width > width + 0.5).length };
    });
    assert.deepEqual(axis.labels, ["Vor 1920", "1920–1949", "1950–1979", "1980–1999", "Ab 2000", "Ohne Jahr"]);
    assert.equal(axis.overlaps, 0);
    assert.equal(axis.outside, 0);
    assert.match(await figure(page, "time"), /^ohne Jahr: \d+ % der Wiki-Seiten, \d+ % der Druckobjekte$/);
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
