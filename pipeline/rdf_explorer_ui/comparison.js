// Quellen, a view of felder.html: the book records of the Wiki and of the three
// print volumes compared by period. Each source keeps its own unit and its own
// denominator, Wiki book pages beside print book editions, and no figure adds
// them. The left block shows how each source spreads over the periods of the
// recorded year, as a share of the source or, on request, as a count on one
// scale for all sources. The right block shows how many records of each source
// hold year, place, publisher and extent in the chosen period, each bar on the
// track of its own source. The exact patterns of the chosen source follow
// below. Records without a year form the period "Unbekannt", drawn as a gap.
import { count, fieldLabel, percent } from "./fields.js";
import { drawPatterns, marks, NARROW, svg } from "./field-patterns.js";
import { ROLES } from "./unit-model.js";

const $ = (id) => document.getElementById(id);
const sum = (values) => values.reduce((total, n) => total + n, 0);
// The comparison names the extent "Umfang", the flat export "Seitenzahl".
const SHARED = { Umfang: "Seitenzahl" };

export async function mount(page) {
  const response = await fetch("comparison.json");
  if (!response.ok) throw new Error(response.status);
  const data = await response.json();
  const fieldBit = (index) => 1 << (data.fields.length - 1 - index);
  const unknown = data.periods.length - 1;
  const periods = $("comparison-period");
  periods.add(new Option("Alle Zeiträume", "all"));
  data.periods.forEach((period, index) => periods.add(new Option(period, String(index))));
  const period = page.param("zeitraum") ?? "";
  const state = {
    period: /^\d+$/.test(period) && Number(period) < data.periods.length ? Number(period) : -1,
    source: data.sources.some((s) => s.id === page.param("quelle")) ? page.param("quelle") : data.sources[0].id,
    count: page.param("zeitmass") === "anzahl",
  };
  const host = $("sources");
  const patternsHost = $("source-patterns");

  function persist() {
    page.setParam("zeitraum", state.period < 0 ? null : state.period);
    page.setParam("quelle", state.source === data.sources[0].id ? null : state.source);
    page.setParam("zeitmass", state.count ? "anzahl" : null);
  }

  const masksOf = (source) =>
    state.period < 0
      ? source.counts[0].map((_, mask) => sum(source.counts.map((row) => row[mask])))
      : source.counts[state.period];
  const span = () => (state.period < 0 ? "alle Zeiträume" : data.periods[state.period]);
  const records = (source, n) => count.format(n) + " " + source.unit;

  // A mark that changes the shared field is drawn anew by the page; it keeps focus by its key.
  let refocus = null;

  function render(focusKey = refocus) {
    refocus = null;
    periods.value = state.period < 0 ? "all" : String(state.period);
    $("comparison-scale").setAttribute("aria-pressed", String(state.count));
    const highlight = data.fields.findIndex((f) => (SHARED[f] || f) === page.field);
    const selected = data.sources.find((s) => s.id === state.source);
    const selectedMasks = masksOf(selected);
    const cohort = sum(selectedMasks);
    page.setTotal(selected.label + ", " + span() + ": " + records(selected, cohort));
    draw(highlight);
    const has = (mask, i) => Boolean(mask & fieldBit(i));
    const patterns = selectedMasks
      .map((n, mask) => ({ mask, n }))
      .filter(({ n }) => n)
      .sort((a, b) => b.n - a.n || b.mask - a.mask);
    if (!patterns.length) {
      patternsHost.replaceChildren();
      patternsHost.setAttribute("viewBox", "0 0 300 30");
      patternsHost.setAttribute("height", 30);
      svg("text", { y: 20 }, patternsHost).textContent = "Keine Bücher in dieser Auswahl.";
    } else
      drawPatterns(patternsHost, page, {
        fields: data.fields,
        patterns,
        has,
        total: cohort,
        unit: (n) => records(selected, n),
        highlight,
        rows: true,
      });
    persist();
    if (focusKey) {
      const el = host.querySelector('[data-key="' + focusKey + '"]');
      if (el) {
        for (const other of host.querySelectorAll("[data-mark]")) other.setAttribute("tabindex", "-1");
        el.setAttribute("tabindex", "0");
        el.focus({ preventScroll: true });
      }
    }
  }

  function draw(highlight) {
    host.replaceChildren();
    const width = Math.floor(host.parentElement.clientWidth);
    const narrow = width < NARROW;
    const n = data.sources.length;
    // One block of rows, each source named once: periods on the left, fields on
    // the right. A narrow screen turns the column names upwards and draws the
    // field shares as upright bars.
    const labelW = narrow ? 74 : 112;
    const head = narrow ? 58 : 30;
    const rowH = narrow ? 40 : 50;
    const gap = narrow ? 14 : 40;
    const periodW = narrow
      ? Math.min(26, (width - labelW - gap) * 0.58 / data.periods.length)
      : Math.min(78, ((width - labelW) * 0.42) / data.periods.length);
    const fieldsX = labelW + periodW * data.periods.length + gap;
    const fieldW = Math.min(170, (width - fieldsX - (narrow ? 8 : 0)) / data.fields.length);
    const height = head + n * rowH + 4;
    host.setAttribute("viewBox", `0 0 ${width} ${height}`);
    host.setAttribute("height", height);

    const values = data.sources.map((source) =>
      source.counts.map((masks) => (state.count ? sum(masks) : sum(masks) / source.total || 0)),
    );
    const max = Math.max(1e-9, ...values.flat());
    if (state.period >= 0)
      svg("rect", { x: labelW + state.period * periodW, y: 0, width: periodW, height: head + n * rowH, class: "fp-band" }, host);
    if (highlight >= 0)
      svg("rect", { x: fieldsX + highlight * fieldW, y: 0, width: fieldW, height: head + n * rowH, class: "fp-band" }, host);

    // Period names over the left block, field names over the right block.
    data.periods.forEach((period, p) => {
      const x = labelW + p * periodW + periodW / 2;
      const attrs = narrow
        ? { x: x - 3, y: head - 6, transform: `rotate(-60 ${x - 3} ${head - 6})` }
        : { x, y: head - 12, "text-anchor": "middle" };
      svg("text", { ...attrs, class: p === state.period ? "fp-label is-on" : "fp-label" }, host).textContent = period;
    });
    data.fields.forEach((field, f) => {
      const x = fieldsX + f * fieldW + (narrow ? fieldW / 2 - 3 : 6);
      const label = svg(
        "text",
        {
          x,
          y: head - (narrow ? 6 : 12),
          ...(narrow ? { transform: `rotate(-60 ${x} ${head - 6})` } : {}),
          class: (f === highlight ? "fp-label is-on" : "fp-label") + " src-field",
          "data-mark": "",
          "data-key": "f" + f,
          role: "button",
          "aria-pressed": String(f === highlight),
          "data-tip": fieldLabel(SHARED[field] || field) + "\nals Feld der Seite wählen",
          "aria-label": field + " als Feld wählen",
        },
        host,
      );
      label.textContent = field;
      label.addEventListener("click", () => {
        refocus = label.dataset.key;
        page.setField(f === highlight ? "" : SHARED[field] || field);
      });
    });

    data.sources.forEach((source, s) => {
      const masks = masksOf(source);
      const total = sum(masks);
      const chosen = source.id === state.source;
      {
        const y0 = head + s * rowH;
        const name = svg(
          "text",
          {
            x: 0,
            y: y0 + rowH / 2,
            dy: "0.35em",
            class: (chosen ? "fp-label is-on" : "fp-label") + " src-source",
            "data-mark": "",
            "data-key": "s" + s,
            role: "button",
            "aria-pressed": String(chosen),
            "data-tip": source.label + "\n" + records(source, source.total) + " insgesamt",
            "aria-label": source.label + ", " + records(source, source.total) + ", Muster zeigen",
          },
          host,
        );
        name.textContent = source.label;
        name.addEventListener("click", () => {
          state.source = source.id;
          render(name.dataset.key);
        });
      }
      // Periods: a column per period, its height the share of the source or the count.
      source.counts.forEach((periodMasks, p) => {
        const value = sum(periodMasks);
        const x = labelW + p * periodW;
        const y = head + s * rowH;
        const pressed = state.period === p && chosen;
        const g = svg(
          "g",
          {
            class: "src-period",
            "data-mark": "",
            "data-key": "p" + s + "." + p,
            "data-active": String(pressed),
            role: "button",
            "aria-pressed": String(pressed),
            "data-tip":
              source.label + ", " + data.periods[p] + "\n" + records(source, value) + ", " + percent.format(value / (source.total || 1)) + " von " + count.format(source.total),
            "aria-label":
              source.label + ", " + data.periods[p] + ", " + records(source, value) + " von " + count.format(source.total),
          },
          host,
        );
        svg("rect", { x, y, width: periodW, height: rowH, class: "fp-hit" }, g);
        const h = Math.max(value ? 1.5 : 0, ((rowH - 10) * values[s][p]) / max);
        svg(
          "rect",
          {
            x: x + periodW * 0.2,
            y: y + rowH - 4 - h,
            width: periodW * 0.6,
            height: h,
            fill: p === unknown ? ROLES.gap : ROLES.bar,
            class: p === unknown ? "fp-empty" : "",
          },
          g,
        );
        svg("line", { x1: x + 2, x2: x + periodW - 2, y1: y + rowH - 4, y2: y + rowH - 4, class: "src-base" }, g);
        g.addEventListener("click", () => {
          const same = state.period === p && chosen;
          state.period = same ? -1 : p;
          state.source = source.id;
          render(g.dataset.key);
        });
      });
      // Fields: a bar on the track of the source, its length the share holding the field.
      data.fields.forEach((field, f) => {
        const held = sum(masks.filter((_, mask) => mask & fieldBit(f)));
        const x = fieldsX + f * fieldW + 6;
        const y = head + s * rowH;
        const trackW = fieldW - 18;
        const trackH = rowH - 10;
        const g = svg(
          "g",
          {
            class: "src-share",
            "data-mark": "",
            "data-key": "v" + s + "." + f,
            role: "img",
            "data-tip":
              source.label + ", " + span() + "\n" + field + " bei " + count.format(held) + " von " + records(source, total) + (total ? " (" + percent.format(held / total) + ")" : ""),
            "aria-label": source.label + ", " + span() + ", " + field + ": " + count.format(held) + " von " + count.format(total),
          },
          host,
        );
        svg("rect", { x: x - 6, y, width: fieldW, height: rowH, class: "fp-hit" }, g);
        const fill = f === highlight ? ROLES.accent : ROLES.bar;
        if (narrow) {
          const cx = fieldsX + f * fieldW + fieldW / 2 - 5;
          svg("rect", { x: cx, y: y + 5, width: 10, height: trackH, class: "src-track" }, g);
          const h = total && held ? Math.max(1.5, (trackH * held) / total) : 0;
          if (h) svg("rect", { x: cx, y: y + 5 + trackH - h, width: 10, height: h, fill }, g);
        } else {
          svg("rect", { x, y: y + rowH / 2 - 6, width: trackW, height: 12, class: "src-track" }, g);
          if (total && held)
            svg("rect", { x, y: y + rowH / 2 - 6, width: Math.max(1.5, (trackW * held) / total), height: 12, fill }, g);
        }
      });
    });
    marks(host, page);
  }

  periods.onchange = () => {
    state.period = periods.value === "all" ? -1 : Number(periods.value);
    render();
  };
  $("comparison-scale").onclick = () => {
    state.count = !state.count;
    render();
  };
  let lastWidth = null;
  new ResizeObserver(() => {
    const width = host.parentElement.clientWidth;
    if (!width || width === lastWidth) return;
    lastWidth = width;
    render();
  }).observe(host.parentElement);
  return { render: () => render() };
}
