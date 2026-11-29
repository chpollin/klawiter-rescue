// Browser check of the Druckvorschläge panel on the dashboard. PLAYWRIGHT_DIR
// and PLAYWRIGHT_CHANNEL follow tests/rdf_explorer_smoke.cjs; EXPLORER_URL
// names the running explorer.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

const root = process.env.EXPLORER_URL || "http://127.0.0.1:8774/";
const base = new URL("dashboard.html", root).href;
const panel = '[data-panel="network"]';

async function ready(page) {
  await page.locator("#dash:not([hidden])").waitFor();
  await page.locator(`${panel} .network-glyph`).first().waitFor();
  await page.locator('[data-panel="holdings"] .holdings-seg').first().waitFor();
}

const figure = (page, name) => page.locator(`[data-panel="${name}"] .panel-figure`).innerText();
// How many figures are drawn in each state; a change of selection changes it.
const states = (page) =>
  page
    .locator(`${panel} .network-glyph`)
    .evaluateAll((links) => links.map((a) => a.dataset.state).join(""));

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
    const data = await page.evaluate(() => fetch("network.json").then((r) => r.json()));

    // Default state: one figure per component; at rest the print objects and
    // Wiki pages in the network, each in its own unit.
    assert.equal(await page.locator(`${panel} .network-glyph`).count(), data.components.length);
    const rest = await figure(page, "network");
    const parts = rest.match(/^im Netz ([\d.]+) Druckobjekte, ([\d.]+) Wiki-Seiten$/);
    assert(parts, rest);
    assert.equal(Number(parts[1].replace(/\./g, "")), data.print.id.length);
    assert.equal(await page.locator(`${panel} .network-body`).count(), 1);
    assert.equal(await page.locator(`${panel} [tabindex="0"]`).count(), 2, "one tab stop for classes, one for figures");

    // The labels name the three parts of netz.html, and the disc is split by
    // Wiki page: its strips add up to the large group's print objects, and the
    // two largest strips are named, Die Welt von Gestern among them.
    assert.deepEqual(await page.locator(`${panel} .network-class .network-label`).allTextContents(), [
      "Paare",
      "kleine Gruppen",
      "Große Gruppe",
    ]);
    const giant = data.components[0];
    const strips = await page.locator(`${panel} .network-strip`).evaluateAll((links) => links.map((a) => a.getAttribute("aria-label")));
    const sum = strips.reduce((n, label) => n + Number(/([\d.]+) Druckobjekte? der großen Gruppe/.exec(label)[1].replace(/\./g, "")), 0);
    assert.equal(sum, giant.print.length);
    const names = await page.locator(`${panel} .network-strip-label`).allTextContents();
    assert.equal(names.length, 2);
    assert(names.includes("Die Welt von Gestern"), names.join());
    // A named strip leads to its page in netz.html; a plain click narrows to the group.
    const welt = page.locator(`${panel} .network-strip`).first();
    assert.match(decodeURIComponent(await welt.getAttribute("href")), new RegExp("netz\\.html\\?.*komponente=.*seiten=\\d+"));
    await welt.click();
    assert.match(await page.locator("#criteria").innerText(), /Gruppe: /);
    assert.equal(await welt.getAttribute("aria-pressed"), "true");
    await welt.click();
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Gruppe: /);
    // Print objects without a read title are hollow marks.
    assert(await page.locator(`${panel} .network-open`).count() > 0);

    for (const size of [
      { width: 1366, height: 768 },
      { width: 1280, height: 800 },
    ]) {
      await page.setViewportSize(size);
      await page.waitForTimeout(250);
      const result = await fits(page);
      assert.equal(result.scrolls, false, "document scrolls at " + size.width);
      assert.deepEqual(result.overflowing, [], "region needs scrolling at " + size.width);
    }

    // A filter criterion changes the number and the drawing.
    const drawnBefore = await states(page);
    await page.locator("#f-abgleich-1").click();
    assert.notEqual(await figure(page, "network"), rest);
    assert.notEqual(await states(page), drawnBefore);
    await page.locator("#f-abgleich-1").click();
    assert.equal(await figure(page, "network"), rest);

    // A label chooses its classes together and sets a criterion for every panel.
    const holdingsBefore = await figure(page, "holdings");
    const small = page.locator(`${panel} .network-class`, { hasText: "kleine Gruppen" });
    await small.locator(".network-label").click();
    assert.equal(await small.getAttribute("aria-pressed"), "true");
    assert.match(await page.locator("#criteria").innerText(), /Netzform: Fächer oder Gabeln oder Knäuel/);
    assert.notEqual(await figure(page, "holdings"), holdingsBefore);
    const narrowed = await figure(page, "network");
    assert.notEqual(narrowed, rest);
    assert.match(decodeURIComponent(page.url()), /k=netzform:1\.2\.3/);
    assert.doesNotMatch(decodeURIComponent(await page.locator("#title-network").getAttribute("href")), /form=/);
    const pairs = page.locator(`${panel} .network-class`, { hasText: "Paare" });
    await pairs.locator(".network-label").click();
    assert.match(decodeURIComponent(page.url()), /k=netzform:0\.1\.2\.3/);
    await pairs.locator(".network-label").click();
    const crowded = await fits(page);
    assert.equal(crowded.scrolls, false);
    assert.deepEqual(crowded.overflowing, []);

    // The state survives a reload.
    const holdingsChosen = await figure(page, "holdings");
    await page.reload();
    await ready(page);
    assert.equal(await figure(page, "network"), narrowed);
    assert.equal(await figure(page, "holdings"), holdingsChosen);
    assert.equal(
      await page.locator(`${panel} .network-class`, { hasText: "kleine Gruppen" }).getAttribute("aria-pressed"),
      "true",
    );

    // Keyboard: Enter on the focused class label releases the classes again.
    await page.locator(`${panel} .network-class`, { hasText: "kleine Gruppen" }).focus();
    await page.keyboard.press("Enter");
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Netzform/);
    assert.equal(await figure(page, "network"), rest);

    // Finding 4: a lit figure holds a unit the class choice keeps, so a class
    // with lit figures gives units and a class without gives none.
    for (const url of ["?k=typ:1", "?k=abgleich:2.3&merkmal=Ort"]) {
      await page.goto(base + url);
      await ready(page);
      const printShown = Number((await figure(page, "network")).match(/([\d.]+) Druckobjekte/)[1].replace(/\./g, ""));
      if (url === "?k=typ:1") assert.equal(printShown, 0, "a Wiki type keeps no print object");
      for (const label of await page.locator(`${panel} .network-class`).all()) {
        await label.focus();
        const tip = await page.locator(".dash-tip").innerText();
        const comps = Number(tip.match(/([\d.]+) Gruppen? in der Auswahl/)[1].replace(/\./g, ""));
        const gives = tip.match(/Wahl ergibt ([\d.]+) Druckobjekte?, ([\d.]+) Wiki-Seiten?/);
        const units = Number(gives[1].replace(/\./g, "")) + Number(gives[2].replace(/\./g, ""));
        assert.equal(comps > 0, units > 0, url + ": " + tip);
      }
    }
    await page.goto(base);
    await ready(page);

    // Finding 3: a figure narrows every panel to the units of its component.
    const amok = data.components.findIndex((c) => c.print.includes(data.print.id.indexOf("I/A/1#1")));
    const glyphs = page.locator(`${panel} .network-glyph`);
    const target = await glyphs.evaluateAll(
      (links, id) => links.findIndex((a) => decodeURIComponent(a.getAttribute("href")).endsWith("komponente=" + id)),
      data.components[amok].id,
    );
    assert(target >= 0, "the Amok component has a figure");
    await glyphs.nth(target).click();
    assert.equal(new URL(page.url()).pathname.endsWith("dashboard.html"), true, "a plain click stays on the dashboard");
    assert.equal(await glyphs.nth(target).getAttribute("aria-pressed"), "true");
    assert.match(await page.locator("#criteria").innerText(), /Gruppe: Amok/);
    const comp = data.components[amok];
    assert.equal(
      await figure(page, "holdings"),
      `${comp.pages.length} Wiki-Seite${comp.pages.length === 1 ? "" : "n"}, ${comp.print.length} Druckobjekt${comp.print.length === 1 ? "" : "e"}`,
    );
    // The panel title carries the component to netz.html.
    assert.match(decodeURIComponent(await page.locator("#title-network").getAttribute("href")), new RegExp("komponente=" + comp.id.replace(/[#/]/g, ".") + "$"));
    // The state survives a reload; Enter on the figure releases it.
    await page.reload();
    await ready(page);
    assert.match(await page.locator("#criteria").innerText(), /Gruppe: Amok/);
    await glyphs.nth(target).focus();
    await page.keyboard.press("Enter");
    assert.doesNotMatch(await page.locator("#criteria").innerText(), /Gruppe: /);
    await glyphs.nth(target).click();

    // The panel title leads to netz.html with the component open.
    await page.locator("#title-network").click();
    await page.waitForURL(/netz\.html\?komponente=/);
    await page.locator("#net-component-title").waitFor();
    assert.match(await page.locator("#net-component-title").innerText(), /Amok/);
    assert.equal(
      await page.locator(`#net-figure .network-glyph[aria-current="true"]`).count(),
      1,
    );

    assert.deepEqual(errors, []);
    console.log("network panel smoke ok");
  } finally {
    await browser.close();
  }
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
