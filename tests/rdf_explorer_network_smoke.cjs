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

    // One total at rest; its parts in both units lie in its tooltip and add
    // up to their own totals.
    const giant = data.components[0];
    assert(giant.print.length + giant.targets.length > 100, "the first group is the large one");
    const tipText = () => page.locator("#net-tip").innerText();
    assert.equal(number(await page.locator("#net-total").innerText()), data.print.id.length);
    await page.locator("#net-total").focus();
    const totalTip = (await tipText()).split("\n");
    const partSum = (line) => numbers(line.split(": ").at(-1)).reduce((a, b) => a + b, 0);
    assert.equal(partSum(totalTip[1]), data.print.id.length, totalTip[1]);
    assert.equal(numbers(totalTip[1]).at(-1), giant.print.length);
    const wikiPages = new Set(data.components.flatMap((c) => c.pages)).size;
    assert.equal(number(totalTip[2]), wikiPages);
    assert.equal(partSum(totalTip[2]), wikiPages, totalTip[2]);

    // The key stands at the drawing as icons whose names give its reading.
    const key = (
      await page.locator("#net-key .net-chip").evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")))
    ).join(" ");
    for (const phrase of ["Druckobjekt links", "gestrichelt", "Wiki-Ziel rechts", "ohne gelesenen Titel", "Nichts ist bestätigt"])
      assert(key.includes(phrase), key);
    // At rest the tool row carries no other number than the total.
    const restText = await page.locator(".net-tools").innerText();
    assert.deepEqual(numbers(restText), [data.print.id.length], restText);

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
    assert.deepEqual(numbers(await weltLabel.textContent()), [], "strip names carry no count at rest");
    const weltStrip = strips.find((label) => label.startsWith("Die Welt von Gestern"));
    assert.equal(
      numbers(weltStrip.split(", ").find((part) => / der großen Gruppe von /.test(part)))[0],
      data.print.page.filter((pg, p) => giantPrints.has(p) && String(pg) === welt).length,
    );
    assert.equal(await page.locator("#net-figure .network-strip.is-rest").count(), 1);

    // Every unit: the classes add up to the total of that unit alone.
    const totals = [
      data.components.length,
      data.print.id.length,
      data.targets.iri.length,
    ];
    // Class icons are the click targets; the figures inside a class open components.
    const classes = page.locator("#net-figure .network-class");
    assert.equal(await classes.count(), 5);
    const sums = [0, 0, 0];
    for (let i = 0; i < (await classes.count()); i++) {
      await classes.nth(i).locator(".network-class-icon").click();
      const text = await page.locator("#net-selection").innerText();
      const figures = Object.fromEntries(
        [...text.matchAll(/([\d.]+) (Gruppe|Druckobjekt|Wiki-Ziel)/g)].map((m) => [m[2], Number(m[1].replace(/\./g, ""))]),
      );
      // The large group is one group, so its line names only its units.
      if (i === 4) figures.Gruppe = 1;
      ["Gruppe", "Druckobjekt", "Wiki-Ziel"].forEach((unit, k) => (sums[k] += figures[unit]));
      await classes.nth(i).locator(".network-class-icon").click();
    }
    assert.deepEqual(sums, totals);

    // A class selects its figures, and the state comes back from the URL.
    const fans = page.locator('#net-figure .network-class[aria-label^="Fächer"]');
    await fans.locator(".network-class-icon").click();
    assert.equal(new URL(page.url()).searchParams.get("form"), "1");
    const listed = number(await page.locator("#net-selection").innerText());
    assert.equal(await page.locator('#net-figure .network-glyph[data-state="on"]').count(), listed);
    await page.reload();
    await page.locator("#net-figure .network-glyph").first().waitFor();
    assert.equal(
      await page.locator('#net-figure .network-class[aria-label^="Fächer"]').getAttribute("aria-pressed"),
      "true",
    );
    assert.equal(number(await page.locator("#net-selection").innerText()), listed);

    // Choosing the large group opens what holds it together beside the disc:
    // causes counted from the proposals, each filling its share of the strips.
    await page.goto(base + "netz.html");
    await page.locator("#net-figure .network-glyph").first().waitFor();
    assert(await page.locator("#net-cause").isHidden());
    await classes.nth(4).locator(".network-class-icon").click();
    assert.equal(new URL(page.url()).searchParams.get("form"), "4");
    await page.locator("#net-cause").waitFor();
    const causeItems = page.locator(".net-cause-item");
    assert.equal(await causeItems.count(), 3);
    const edgesOfPrint = (p) => data.edges.filter((e) => e[0] === p);
    const isWhole = (t) => data.targets.iri[t].startsWith("klawiter:entry/");
    const expected = [
      giant.print.filter((p) => new Set(edgesOfPrint(p).map((e) => data.targets.page[e[1]])).size > 1).length,
      giant.print.filter((p) => edgesOfPrint(p).every((e) => isWhole(e[1]))).length,
    ];
    for (const [i, n] of expected.entries())
      assert.equal(number(await causeItems.nth(i).locator(".net-count-n").innerText()), n, "cause " + i);
    assert.equal(await causeItems.first().getAttribute("aria-pressed"), "true");
    await page.mouse.move(2, 2);
    const filled = () =>
      page.locator("#net-figure .network-strip-mark").evaluateAll((rects) => rects.map((r) => Number(r.getAttribute("width"))));
    const bridgesFill = await filled();
    assert(bridgesFill.some((w) => w > 0), "a cause fills the strips");
    await causeItems.nth(1).click();
    await page.mouse.move(2, 2);
    assert.equal(await causeItems.nth(1).getAttribute("aria-pressed"), "true");
    assert.notDeepEqual(await filled(), bridgesFill);
    await page.locator("#net-cause-close button").click();
    assert(await page.locator("#net-cause").isHidden());
    assert.equal(new URL(page.url()).searchParams.get("form"), null);
    assert((await filled()).every((w) => w === 0), "no fill without a chosen cause");

    // Every icon has an accessible name, and its tooltip opens on keyboard focus.
    async function iconsNamedWithTips(scope) {
      const icons = page.locator(scope + " :is(.net-chip, .net-icon-button, .network-class)");
      const n = await icons.count();
      assert(n > 0, scope);
      for (let i = 0; i < n; i++) {
        const icon = icons.nth(i);
        if (!(await icon.isVisible()) || (await icon.evaluate((el) => el.disabled === true))) continue;
        const name = await icon.getAttribute("aria-label");
        assert(name && name.trim().length > 2, scope + " icon " + i + " has no name");
        await page.locator("#net-tip").evaluate((tip) => (tip.hidden = true));
        await icon.focus();
        assert(await page.locator("#net-tip").isVisible(), "tooltip on focus: " + name);
        assert((await tipText()).length > 2, name);
      }
    }
    await classes.nth(4).locator(".network-class-icon").click();
    await page.locator("#net-cause").waitFor();
    await iconsNamedWithTips(".net-overview");
    await classes.nth(4).locator(".network-class-icon").click();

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
    await iconsNamedWithTips("#net-component");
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
