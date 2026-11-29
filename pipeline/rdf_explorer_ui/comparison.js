const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("de");
const percent = new Intl.NumberFormat("de", {
  style: "percent",
  maximumFractionDigits: 1,
});
const sum = (values) => values.reduce((total, n) => total + n, 0);
const fieldBit = (index, fields) => 1 << (fields.length - 1 - index);

function node(tag, text) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  return el;
}

function renderTable(table, labels) {
  table.replaceChildren();
  const header = table.createTHead().insertRow();
  for (const label of labels) {
    const th = node("th", label);
    th.scope = "col";
    header.append(th);
  }
  return table.createTBody();
}

function rowLabel(row, text) {
  const th = node("th", text);
  th.scope = "row";
  row.append(th);
}

function shareCell(value, total) {
  const cell = node("td", total ? percent.format(value / total) : "–");
  cell.className = "source-share";
  if (total) cell.style.setProperty("--share", (100 * value) / total + "%");
  return cell;
}

function setup(data) {
  const params = new URLSearchParams(location.search);
  const periods = $("comparison-period");
  const sources = $("comparison-source");
  const scale = $("comparison-date-scale");
  if (params.get("zeitmass") === "anzahl") scale.value = "count";
  periods.add(new Option("Alle Zeiträume", "all"));
  data.periods.forEach((period, index) =>
    periods.add(new Option(period, String(index))),
  );
  for (const source of data.sources)
    sources.add(new Option(source.label, source.id));
  if (
    Array.from(periods.options).some(
      (option) => option.value === params.get("zeitraum"),
    )
  )
    periods.value = params.get("zeitraum");
  if (data.sources.some((source) => source.id === params.get("quelle")))
    sources.value = params.get("quelle");

  function persist() {
    const url = new URL(location.href);
    if (periods.value === "all") url.searchParams.delete("zeitraum");
    else url.searchParams.set("zeitraum", periods.value);
    if (sources.value === data.sources[0].id) url.searchParams.delete("quelle");
    else url.searchParams.set("quelle", sources.value);
    if (scale.value === "count") url.searchParams.set("zeitmass", "anzahl");
    else url.searchParams.delete("zeitmass");
    history.replaceState(null, "", url);
  }

  function render(focusId) {
    const period = periods.value === "all" ? -1 : Number(periods.value);
    const dateRows = renderTable($("date-matrix"), ["Quelle", ...data.periods]);
    const coverageRows = renderTable($("source-fields"), [
      "Quelle",
      ...data.fields,
      "Anzahl",
    ]);
    $("comparison-cohort").textContent =
      period < 0 ? "Alle Zeiträume" : data.periods[period];
    const maxPeriod = Math.max(
      1,
      ...data.sources.flatMap((source) => source.counts.map(sum)),
    );
    let selectedMasks;
    let selectedSource;
    for (const source of data.sources) {
      const dates = dateRows.insertRow();
      rowLabel(dates, source.label + " (" + number.format(source.total) + ")");
      source.counts.forEach((masks, index) => {
        const n = sum(masks);
        const cell = shareCell(n, source.total);
        const shade =
          scale.value === "count"
            ? (100 * n) / maxPeriod + "%"
            : cell.style.getPropertyValue("--share");
        cell.className = "";
        const button = node(
          "button",
          scale.value === "count" ? number.format(n) : cell.textContent,
        );
        button.type = "button";
        button.id = "period-" + source.id + "-" + index;
        button.className = "comparison-period";
        button.style.setProperty("--share", shade);
        button.setAttribute(
          "aria-label",
          source.label +
            ", " +
            data.periods[index] +
            ", " +
            number.format(n) +
            " von " +
            number.format(source.total),
        );
        button.setAttribute(
          "aria-pressed",
          String(period === index && sources.value === source.id),
        );
        button.onclick = () => {
          periods.value =
            periods.value === String(index) && sources.value === source.id
              ? "all"
              : String(index);
          sources.value = source.id;
          render(button.id);
        };
        dates.append(cell);
        cell.replaceChildren(button);
      });
      const masks =
        period < 0
          ? source.counts[0].map((_, mask) =>
              sum(source.counts.map((row) => row[mask])),
            )
          : source.counts[period];
      const total = sum(masks);
      const coverage = coverageRows.insertRow();
      rowLabel(coverage, source.label);
      for (const [index] of data.fields.entries()) {
        const n = sum(
          masks.filter((_, mask) => mask & fieldBit(index, data.fields)),
        );
        const td = shareCell(n, total);
        td.setAttribute(
          "aria-label",
          number.format(n) + " von " + number.format(total),
        );
        coverage.append(td);
      }
      coverage.append(node("td", number.format(total)));
      if (sources.value === source.id) {
        selectedSource = source;
        selectedMasks = masks;
      }
    }
    const total = sum(selectedMasks);
    $("source-cohort").textContent =
      number.format(total) + " " + selectedSource.unit + " / ● belegt";
    const patterns = $("source-patterns");
    patterns.replaceChildren();
    if (!total) patterns.append(node("p", "Keine Bücher in dieser Auswahl."));
    else {
      const table = node("table");
      const body = renderTable(table, [...data.fields, "Anzahl", "Anteil"]);
      const values = selectedMasks
        .map((n, mask) => [n, mask])
        .filter(([n]) => n)
        .sort(([a], [b]) => b - a);
      for (const [n, mask] of values) {
        const row = body.insertRow();
        data.fields.forEach((field, index) => {
          const present = Boolean(mask & fieldBit(index, data.fields));
          const cell = node("td", present ? "●" : "–");
          cell.className = present ? "source-dot" : "source-empty";
          cell.setAttribute(
            "aria-label",
            field + (present ? " belegt" : " leer"),
          );
          row.append(cell);
        });
        row.append(node("td", number.format(n)), shareCell(n, total));
      }
      patterns.append(table);
    }
    persist();
    if (focusId) $(focusId).focus({ preventScroll: true });
  }

  periods.disabled = false;
  periods.onchange = sources.onchange = scale.onchange = () => render();
  render();
  $("comparison-status").hidden = true;
  $("comparison-charts").hidden = false;
}

try {
  const response = await fetch("comparison.json");
  if (!response.ok) throw new Error(response.status);
  setup(await response.json());
} catch {
  $("comparison-status").textContent =
    "Der Quellenvergleich konnte nicht geladen werden.";
}
