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
    await page.locator("#net-figure .network-glyph").first().waitFor();
    const data = await page.evaluate(() =>
      fetch("network.json").then((r) => r.json()),
    );
    // One figure per group.
    assert.equal(
      await page.locator("#net-figure .network-glyph").count(),
      data.components.length,
    );
    // The first figure of a text, with German thousands separators.
    const number = (text) => Number(/[\d.]+/.exec(text)[0].replace(/\./g, ""));
    const numbers = (text) => [...text.matchAll(/[\d.]*\d/g)].map((m) => Number(m[0].replace(/\./g, "")));
    assert.equal(await page.locator("#net-selection").innerText(), "");

    // The two bars at rest: print objects and Wiki pages, each split into
    // three named parts that add up to its own total.
    const giant = data.components[0];
    assert(giant.print.length + giant.targets.length > 100, "the first group is the large one");
    for (const [bar, total] of [
      ["#net-print-bar", data.print.id.length],
      ["#net-wiki-bar", new Set(data.components.flatMap((c) => c.pages)).size],
    ]) {
      assert.equal(number(await page.locator(bar + " figcaption").innerText()), total);
      const names = await page.locator(bar + " .net-seg-name").allInnerTexts();
      assert.deepEqual(names.map((t) => t.replace(/ [\d.]+$/, "")), ["Paare", "kleine Gruppen", "große Gruppe"]);
      assert.equal(names.map((t) => numbers(t).at(-1)).reduce((a, b) => a + b, 0), total, bar);
    }
    assert.equal(
      numbers((await page.locator("#net-print-bar .net-seg-name").allInnerTexts())[2]).at(-1),
      giant.print.length,
    );

    // The reading line stands at the drawing.
    const key = await page.locator(".net-key").innerText();
    for (const phrase of ["Druckobjekt links", "vorgeschlagen", "Wiki-Ziel rechts", "ohne gelesenen Titel", "Nichts ist bestätigt."])
      assert(key.includes(phrase), key);

    // Print objects without a read title are hollow dots in the small figures.
    const giantPrints = new Set(giant.print);
    const untitledSmall = data.print.title.filter((t, p) => !t && !giantPrints.has(p)).length;
    const hollow = await page
      .locator("#net-figure .network-glyph .network-open")
      .evaluateAll((paths) => paths.reduce((n, p) => n + (p.getAttribute("d").match(/M/g) || []).length, 0));
    assert.equal(hollow, untitledSmall);

    // The disc is split by Wiki page; its strips add up to the large group's
    // print objects, and the page of Die Welt von Gestern is a named strip.
    const strips = await page
      .locator("#net-figure .network-strip")
      .evaluateAll((links) => links.map((a) => a.getAttribute("aria-label")));
    assert(strips.length > 2);
    const stripSum = strips.reduce((n, label) => n + numbers(label.split(", ").find((part) => / der großen Gruppe von /.test(part)))[0], 0);
    assert.equal(stripSum, giant.print.length);
    const welt = Object.entries(data.pages).find(([, p]) => p.title.startsWith("Die Welt von Gestern"))[0];
    const weltLabel = page.locator("#net-figure .network-strip-label", { hasText: "Die Welt von Gestern" });
    assert.equal(await weltLabel.count(), 1);
    assert.equal(numbers(await weltLabel.textContent()).at(-1), data.print.page.filter((pg, p) => giantPrints.has(p) && String(pg) === welt).length);
    assert(strips.some((label) => label.startsWith("Die Welt von Gestern")));
    assert.equal(await page.locator("#net-figure .network-strip.is-rest").count(), 1);

    // Every unit: the classes add up to the total of that unit alone.
    const totals = [
      data.components.length,
      data.print.id.length,
      data.targets.iri.length,
    ];
    // Labels are the click targets; the figures inside a class open components.
    const classes = page.locator("#net-figure .network-class .network-label");
    const sums = [0, 0, 0];
    for (let i = 0; i < (await classes.count()); i++) {
      await classes.nth(i).click();
      const text = await page.locator("#net-selection").innerText();
      const figures = [...text.matchAll(/([\d.]+) (Gruppe|Druckobjekt|Wiki-Ziel)/g)];
      assert.equal(figures.length, 3, text);
      figures.forEach((m, unit) => (sums[unit] += Number(m[1].replace(/\./g, ""))));
      await classes.nth(i).click();
    }
    assert.deepEqual(sums, totals);

    // A class selects its figures, and the state comes back from the URL.
    const fans = page.locator("#net-figure .network-class", { hasText: "Fächer" });
    await fans.locator(".network-label").click();
    assert.equal(new URL(page.url()).searchParams.get("form"), "1");
    const listed = number(await page.locator("#net-selection").innerText());
    assert.equal(
      await page
        .locator('#net-figure .network-glyph[data-state="on"]')
        .count(),
      listed,
    );
    await page.reload();
    await page.locator("#net-figure .network-glyph").first().waitFor();
    assert.equal(
      await page
        .locator("#net-figure .network-class", { hasText: "Fächer" })
        .getAttribute("aria-pressed"),
      "true",
    );
    assert.equal(number(await page.locator("#net-selection").innerText()), listed);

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

    // A strip of the disc opens the large group with its page expanded, led
    // by the pages and print objects that bind the group.
    await page.goto(base + "netz.html");
    await page
      .locator("#net-figure .network-strip")
      .filter({ has: page.locator("rect") })
      .first()
      .click();
    await page.locator("#net-large").waitFor();
    const shown = await page.locator("#net-shown").innerText();
    assert.match(shown, /^1 von /);
    assert.equal(new URL(page.url()).searchParams.get("seiten"), welt);
    assert.match(await page.locator("#net-component-title").innerText(), /Gruppe|Seiten/);
    const binds = await page.locator("#net-binds").boundingBox();
    const drawingBox = await page.locator("#net-drawing").boundingBox();
    assert(binds && binds.y < drawingBox.y, "the binding pages stand before the drawing");
    assert.equal(
      await page.locator("#net-binds .net-binds-list").first().locator("li").count(),
      6,
    );
    // Untitled print objects are marked in the detail, and only they.
    const nodes = await page
      .locator(".net-prints a.net-node")
      .evaluateAll((links) => links.map((a) => [a.querySelector("strong").textContent, a.classList.contains("is-untitled")]));
    for (const [id, marked] of nodes) assert.equal(marked, !data.print.title[data.print.id.indexOf(id)], id);
    assert(nodes.some(([, marked]) => marked), "the expanded page holds untitled print objects");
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
