// Run against the local RDF explorer's field page with its three views. PLAYWRIGHT_DIR follows the workbench smoke-test convention.
const assert = require("node:assert/strict");
const { createRequire } = require("node:module");
const { join } = require("node:path");
const resolvePackage = process.env.PLAYWRIGHT_DIR
  ? createRequire(join(process.env.PLAYWRIGHT_DIR, "package.json"))
  : require;
const { chromium } = resolvePackage("playwright");

const number = (text) => Number(text.replace(/\./g, ""));

// Sum of the pairs of one column, read from the nodes' accessible names.
async function column(page, col) {
  const labels = await page
    .locator(`#route .node rect[data-key^="${col}."]`)
    .evaluateAll((nodes) => nodes.map((n) => n.getAttribute("aria-label")));
  return labels.reduce((sum, label) => sum + number(label.match(/([\d.]+) Paare?$/)[1]), 0);
}

async function check() {
  const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL });
  try {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    const errors = [];
    page.on("pageerror", (error) => errors.push(error.message));
    const base = process.env.EXPLORER_URL || "http://127.0.0.1:8774/";
    await page.goto(base + "felder.html");
    await page.locator("#route .node rect").first().waitFor();

    // Composition: every column partitions the same pairs, and the total is pages times six fields.
    const total = number((await page.locator("#field-total").innerText()).match(/^[\d.]+/)[0]);
    for (const col of [0, 1, 2, 3]) assert.equal(await column(page, col), total);
    await page.locator("#field-select").selectOption("Ort");
    const perField = number((await page.locator("#field-total").innerText()).match(/^[\d.]+/)[0]);
    assert.equal(perField * 6, total);
    assert.equal(new URL(page.url()).searchParams.get("merkmal"), "Ort");

    // Keyboard selection of a node lists the pages behind it, each opening the holdings page.
    await page.locator('#route [data-key="3.4"]').focus();
    await page.keyboard.press("Enter");
    assert.match(await page.locator("#pick-title").innerText(), /Seitenart ohne Publikation/);
    // Loss rule: no publication on a page function without a publication layer is
    // expected, so no loss strand runs into that node.
    assert.match(await page.locator("#pick-definition").innerText(), /erwartet, kein Verlust/);
    const intoExpected = await page
      .locator("#route .flow")
      .evaluateAll((els) => els.map((e) => e.getAttribute("aria-label")).filter((l) => / nach Seitenart ohne Publikation/.test(l)));
    assert(intoExpected.length > 0);
    assert(intoExpected.every((label) => !label.includes("verloren")), "an expected outcome counts as a loss");
    assert.equal(new URL(page.url()).searchParams.get("wahl"), "3.4");
    assert(await page.locator("#pick-table").isVisible());
    const href = await page.locator("#pick-table tbody a").first().getAttribute("href");
    assert.match(href, /^bestand\.html\?einheit=w\d+&merkmal=Ort$/);
    assert.equal(
      await page.evaluate(() => document.activeElement?.dataset.key),
      "3.4",
    );

    // State survives a reload, and Escape clears the selection.
    await page.reload();
    await page.locator("#pick-table tbody tr").first().waitFor();
    assert.equal(await page.locator("#field-select").inputValue(), "Ort");
    await page.keyboard.press("Escape");
    assert(await page.locator("#pick-table").isHidden());
    assert.equal(new URL(page.url()).searchParams.get("wahl"), null);

    // A flow selects the pairs of one origin between two stages.
    // Flows overlap, so a click at a bounding-box centre may hit another one; the flow is pressed directly.
    await page.locator('#route .flow[data-key="0.1.0.1"]').dispatchEvent("click");
    assert.match(await page.locator("#pick-title").innerText(), /^LLM-Ergänzung nach Textstelle/);
    assert.equal(await page.locator("#route .flow-picked").count() > 0, true);

    // The page function filter narrows the pairs; an invalid pick in the URL is dropped.
    await page.goto(base + "felder.html?merkmal=Verlag&seite=author-page&wahl=9.9");
    await page.locator("#route .node rect").first().waitFor();
    assert.equal(await page.locator("#kind-select").inputValue(), "author-page");
    assert(await page.locator("#pick-table").isHidden());

    await page.goto(base + "felder.html?wahl=0.0");
    await page.locator("#pick-table tbody a").first().click();
    await page.locator("#unit-title").waitFor();
    assert.match(new URL(page.url()).searchParams.get("einheit"), /^w\d+$/);

    // Lost values run as strands through their links; the figure fits its
    // region at this width even with the list below it, so nothing scrolls sideways.
    await page.goto(base + "felder.html?merkmal=Ort&wahl=3.4");
    await page.locator("#pick-table tbody tr").first().waitFor();
    assert((await page.locator("#route .flow-lost").count()) > 0);
    // Headless browsers hide scrollbars; the late page scrollbar that once
    // narrowed the region needs classic ones, so this check runs in its own browser.
    const classic = await chromium.launch({
      channel: process.env.PLAYWRIGHT_CHANNEL,
      ignoreDefaultArgs: ["--hide-scrollbars"],
    });
    try {
      const wide = await classic.newPage({ viewport: { width: 1920, height: 900 } });
      await wide.goto(base + "felder.html?merkmal=Ort&wahl=3.4");
      await wide.locator("#pick-table tbody tr").first().waitFor();
      await wide.waitForTimeout(300);
      const region = await wide.locator(".route-scroll").evaluate((el) => [el.scrollWidth, el.clientWidth]);
      assert(region[0] <= region[1], "route region scrolls sideways: " + region);
    } finally {
      await classic.close();
    }

    // The switch hides the pairs without a value; the columns still partition the pairs.
    const gapKeys = '#route .node rect[data-key="0.2"], #route .node rect[data-key="0.3"]';
    assert((await page.locator(gapKeys).count()) > 0);
    await page.locator("#route-values").click();
    assert.equal(await page.locator("#route-values").getAttribute("aria-pressed"), "true");
    assert.equal(new URL(page.url()).searchParams.get("werte"), "1");
    assert.match(await page.locator("#field-total").innerText(), /mit Wert$/);
    assert.equal(await page.locator(gapKeys).count(), 0);
    const valued = number((await page.locator("#field-total").innerText()).match(/^[\d.]+/)[0]);
    assert(valued < perField);
    for (const col of [0, 1, 2, 3]) assert.equal(await column(page, col), valued);
    await page.reload();
    await page.locator("#route .node rect").first().waitFor();
    assert.equal(await page.locator("#route-values").getAttribute("aria-pressed"), "true");
    assert.equal(await page.locator(gapKeys).count(), 0);

    await combinations(page, base);
    await sources(page, base);
    await shared(page, base);
    await forwarding(page, base);

    await page.setViewportSize({ width: 360, height: 740 });
    for (const [address, ready] of [
      ["felder.html?wahl=3.4", "#pick-table tbody tr"],
      ["felder.html?ansicht=kombinationen&merkmal=Ort", "#combinations .fp-pattern"],
      ["felder.html?ansicht=quellen&zeitraum=3&quelle=A1", "#source-patterns .fp-pattern"],
    ]) {
      await page.goto(base + address);
      await page.locator(ready).first().waitFor();
      assert.equal(
        await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth),
        0,
        address + " scrolls sideways at 360 px",
      );
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}
// Drawn patterns as [mask, pages], read from the marks.
const drawn = (page, host) =>
  page
    .locator(host + " .fp-pattern")
    .evaluateAll((marks) => marks.map((m) => [Number(m.dataset.mask), Number(m.dataset.n)]));
const total = async (page) =>
  number((await page.locator("#field-total").innerText()).match(/[\d.]+(?= Wiki-Seiten$)/)[0]);
const json = (page, name) => page.evaluate((url) => fetch(url).then((r) => r.json()), name);
const sum = (values) => values.reduce((a, b) => a + b, 0);

// Kombinationen: the bars partition the selected pages, the empty pattern
// included, and reproduce the totals of the former overview page per print
// selection and page function, which overview.json still holds.
async function combinations(page, base) {
  await page.goto(base + "felder.html?ansicht=kombinationen");
  await page.locator("#combinations .fp-pattern").first().waitFor();
  const data = await json(page, "overview.json");
  const expect = (scope, kind) => {
    const sections = kind ? [data.scopes[scope][kind]] : Object.values(data.scopes[scope]);
    const masks = new Map();
    for (const section of sections)
      for (const [mask, n] of Object.entries(section.combinations))
        masks.set(Number(mask), (masks.get(Number(mask)) || 0) + n);
    return { total: sum(sections.map((s) => s.total)), masks };
  };
  const all = expect("all", "");
  assert.equal(await total(page), all.total);
  let marks = await drawn(page, "#combinations");
  assert.equal(sum(marks.map(([, n]) => n)), all.total);
  assert.deepEqual(new Map(marks), all.masks);
  assert.equal(new Set(marks.map(([mask]) => mask)).size, marks.length, "a pattern stands twice");
  for (const [scope, kind] of [
    ["all", "edition-page"],
    ["one", "edition-page"],
    ["many", "work-hub"],
    ["one", "author-page"],
  ]) {
    await page.goto(
      base + "felder.html?ansicht=kombinationen&seite=" + kind + (scope === "all" ? "" : "&druck=" + scope),
    );
    await page.locator("#combinations .fp-pattern").first().waitFor();
    const want = expect(scope, kind);
    marks = await drawn(page, "#combinations");
    assert.equal(await total(page), want.total, scope + "/" + kind);
    assert.deepEqual(new Map(marks), want.masks, scope + "/" + kind);
  }
  // With and without the chosen field split the patterns; the denominator stays.
  await page.goto(base + "felder.html?ansicht=kombinationen&seite=edition-page&merkmal=Ort");
  await page.locator("#combinations .fp-pattern").first().waitFor();
  const whole = expect("all", "edition-page").total;
  const bit = 1 << 4;
  await page.locator("#belegung-with").click();
  const withOrt = await drawn(page, "#combinations");
  assert(withOrt.every(([mask]) => mask & bit));
  assert.match(
    await page.locator("#field-total").innerText(),
    new RegExp(" von " + whole.toLocaleString("de") + " Wiki-Seiten$"),
  );
  await page.locator("#belegung-without").press("Enter");
  const withoutOrt = await drawn(page, "#combinations");
  assert(withoutOrt.every(([mask]) => !(mask & bit)));
  assert.equal(sum([...withOrt, ...withoutOrt].map(([, n]) => n)), whole);
  assert.equal(new URL(page.url()).searchParams.get("belegung"), "without");
  // Numbers appear on focus: a mark names its share of the whole selection.
  await page.locator("#combinations .fp-pattern").first().focus();
  assert(await page.locator("#fv-tip").isVisible());
  assert.match(await page.locator("#fv-tip").innerText(), new RegExp("von " + whole.toLocaleString("de")));
  await page.keyboard.press("ArrowRight");
  assert.equal(await page.evaluate(() => document.activeElement.dataset.mask), String(withoutOrt[1][0]));
  await page.reload();
  await page.locator("#combinations .fp-pattern").first().waitFor();
  assert.equal(await page.locator("#belegung-without").getAttribute("aria-pressed"), "true");
}

// Quellen: each source keeps its own denominator, and the period choice
// selects one period of one source as the former matrix did.
async function sources(page, base) {
  await page.goto(base + "felder.html?ansicht=quellen");
  await page.locator("#sources .src-period").first().waitFor();
  const data = await json(page, "comparison.json");
  const a1 = data.sources.findIndex((s) => s.id === "A1");
  await page.locator(`#sources [data-key="p${a1}.3"]`).focus();
  await page.keyboard.press("Enter");
  assert.equal(await page.locator("#comparison-period").inputValue(), "3");
  const state = new URL(page.url()).searchParams;
  assert.equal(state.get("zeitraum"), "3");
  assert.equal(state.get("quelle"), "A1");
  const cohort = sum(data.sources[a1].counts[3]);
  assert.match(
    await page.locator("#field-total").innerText(),
    new RegExp(cohort.toLocaleString("de") + " Druck-Buchausgaben$"),
  );
  assert.equal(sum((await drawn(page, "#source-patterns")).map(([, n]) => n)), cohort);
  // Separate denominators: each field bar counts against its own source's records of the period.
  for (const [s, source] of data.sources.entries()) {
    const label = await page.locator(`#sources [data-key="v${s}.2"]`).getAttribute("aria-label");
    assert(label.endsWith(" von " + sum(source.counts[3]).toLocaleString("de")), label);
  }
  await page.locator("#comparison-scale").click();
  await page.locator("#comparison-period").selectOption("1");
  await page.reload();
  await page.locator("#sources .src-period").first().waitFor();
  assert.equal(new URL(page.url()).searchParams.get("zeitmass"), "anzahl");
  assert.equal(await page.locator("#comparison-scale").getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#comparison-period").inputValue(), "1");
  assert.match(await page.locator("#field-total").innerText(), /^Addendum I, 1920–1949: /);
}

// Field and page function carry across the views; each view keeps its own state.
async function shared(page, base) {
  await page.goto(base + "felder.html?ansicht=kombinationen&druck=many");
  await page.locator("#combinations .fp-pattern").first().waitFor();
  await page.locator("#field-select").selectOption("Seitenzahl");
  await page.locator("#kind-select").selectOption("work-hub");
  await page.locator("#tab-quellen").click();
  await page.locator("#sources .src-period").first().waitFor();
  assert.equal(await page.locator("#field-select").inputValue(), "Seitenzahl");
  assert(await page.locator("#kind-select").isHidden());
  assert.equal(await page.locator('#sources [data-key="f3"]').getAttribute("aria-pressed"), "true");
  await page.locator('#sources [data-key="f1"]').click();
  assert.equal(await page.locator("#field-select").inputValue(), "Ort");
  await page.locator("#tab-quellen").press("ArrowLeft");
  await page.locator("#combinations .fp-pattern").first().waitFor();
  assert.equal(await page.locator("#tab-kombinationen").getAttribute("aria-selected"), "true");
  assert.equal(await page.locator("#druck-many").getAttribute("aria-pressed"), "true");
  await page.locator("#tab-weg").click();
  await page.locator("#route .node rect").first().waitFor();
  assert.equal(await page.locator("#kind-select").inputValue(), "work-hub");
  assert.match(await page.locator("#field-total").innerText(), /Paare? aus Wiki-Seite und Feld$/);
  const state = new URL(page.url()).searchParams;
  assert.equal(state.get("ansicht"), null);
  assert.equal(state.get("merkmal"), "Ort");
  assert.equal(state.get("seite"), "work-hub");
  assert.equal(state.get("druck"), "many");
}

// Every old address of the overview page lands in the view that shows its state.
async function forwarding(page, base) {
  const combos = "#combinations .fp-pattern";
  const periods = "#sources .src-period";
  const route = "#route .node rect";
  for (const [old, path, expected, ready] of [
    ["index.html", "dashboard.html", {}, null],
    ["index.html?skala=anteil&matrix=alle", "dashboard.html", {}, null],
    [
      "index.html?druck=many&belegung=without",
      "felder.html",
      { ansicht: "kombinationen", druck: "many", belegung: "without", seite: "edition-page", merkmal: "Verlag" },
      combos,
    ],
    [
      "index.html?seite=work-hub&merkmal=Ort&belegung=with",
      "felder.html",
      { ansicht: "kombinationen", seite: "work-hub", merkmal: "Ort", belegung: "with" },
      combos,
    ],
    [
      "index.html?zeitraum=3&quelle=A1&zeitmass=anzahl",
      "felder.html",
      { ansicht: "quellen", zeitraum: "3", quelle: "A1", zeitmass: "anzahl" },
      periods,
    ],
    ["index.html#quellenvergleich", "felder.html", { ansicht: "quellen" }, periods],
    ["index.html?merkmal=Sprache&skala=anteil", "felder.html", { merkmal: "Sprache", seite: "edition-page" }, route],
    ["index.html?seite=author-page", "felder.html", { merkmal: "Verlag", seite: "author-page" }, route],
    ["?page=529&read=Verlag", "entry.html", { page: "529", read: "Verlag" }, null],
    ["index.html#529", "entry.html", {}, null],
  ]) {
    await page.goto(base + old);
    await page.waitForURL((url) => url.pathname.endsWith("/" + path));
    if (ready) await page.locator(ready).first().waitFor();
    const url = new URL(page.url());
    for (const [key, value] of Object.entries(expected))
      assert.equal(url.searchParams.get(key), value, old + " " + key);
    assert(!url.searchParams.has("skala") && !url.searchParams.has("matrix"), old);
  }
  // The forwarded state is drawn, not only carried.
  await page.goto(base + "index.html?druck=one&belegung=with&seite=work-hub&merkmal=Ort");
  await page.locator(combos).first().waitFor();
  assert.equal(await page.locator("#druck-one").getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#belegung-with").getAttribute("aria-pressed"), "true");
  assert.equal(await page.locator("#kind-select").inputValue(), "work-hub");
  await page.goto(base + "index.html?zeitraum=3&quelle=A1");
  await page.locator(periods).first().waitFor();
  assert.equal(await page.locator('#sources [data-key="p2.3"]').getAttribute("aria-pressed"), "true");
  await page.goto(base + "index.html?page=529&read=Verlag");
  await page.locator('.field-row[data-field="Verlag"] mark').waitFor();
}

check().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
