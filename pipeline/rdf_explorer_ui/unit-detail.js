// Detail of one unit, shared by the holdings page and the dashboard dialog:
// the source text with the located values marked and the fields as switches
// for the marks. Beside it, a Wiki page with a publication layer shows the
// timeline of its publications (works-timeline.js, the drawing of werke.html),
// whose marks select a publication's slice of the text and list its proposed
// print objects; works.json loads once, at the first such page. Any other unit
// shows the proposed links between targets and print objects as dashed lines,
// because a proposal is drawn weaker than a decision would be.
import { FIELD_NAMES, SOURCES, node } from "./unit-model.js";
import {
  PUBLICATION,
  createTimeline,
  loadWorks,
  markDetail,
  summary,
} from "./works-timeline.js";

// els holds the elements to fill: title, meta, open (entry link), fields, text
// and links. onUnit(unit) is called when a linked unit is chosen.
export function createUnitDetail(data, helpers, els, { onUnit }) {
  const { isWiki, local, title, meta, wikiCount, printIndex, wikiIndex } =
    helpers;
  const shards = new Map();
  let current = null;
  let activeField = null;
  let slice = null;
  let relink = () => {};

  async function record(unit) {
    const i = local(unit);
    const name = (isWiki(unit) ? "wiki-" : "print-") + Math.floor(i / data.shard);
    if (!shards.has(name))
      shards.set(
        name,
        fetch("detail/" + name + ".json").then((response) => {
          if (!response.ok) throw new Error(response.status);
          return response.json();
        }),
      );
    return (await shards.get(name))[i % data.shard];
  }

  // Resolves to false when another unit was shown while this one loaded.
  async function show(unit) {
    current = unit;
    activeField = null;
    slice = null;
    els.title.textContent = title(unit);
    els.meta.textContent = meta(unit);
    els.open.hidden = !isWiki(unit);
    if (isWiki(unit)) els.open.href = "entry.html?page=" + data.wiki.id[unit];
    try {
      const rec = await record(unit);
      if (current !== unit) return false;
      if (!isWiki(unit)) els.meta.textContent = meta(unit) + ", PDF-Seite " + rec.pdfPage;
      drawText(rec);
      if (isWiki(unit) && rec.publications.length) await drawWorks(unit, rec);
      else drawLinks(unit, rec);
    } catch {
      els.text.textContent = "Der Quelltext konnte nicht geladen werden.";
      els.fields.replaceChildren();
      els.links.replaceChildren();
    }
    return true;
  }

  function drawText(rec) {
    const text = rec.text;
    const spans = rec.spans;
    const chips = els.fields;
    chips.replaceChildren();
    const box = els.text;
    box.replaceChildren();
    if (!text) {
      box.textContent = "Für diese Einheit liegt kein Quelltext vor.";
      return;
    }
    const totals = new Map();
    for (const [, , field] of spans) {
      const name = FIELD_NAMES[field] || field;
      totals.set(name, (totals.get(name) || 0) + 1);
    }
    for (const [name, n] of totals) {
      const chip = node("button", name + " " + n);
      chip.type = "button";
      chip.setAttribute("aria-pressed", String(activeField === name));
      chip.onclick = () => {
        activeField = activeField === name ? null : name;
        drawText(rec);
      };
      chips.append(chip);
    }
    // The shortest value wins a character, so a publisher inside an imprint stays visible.
    const owner = new Int32Array(text.length).fill(-1);
    const byLength = spans
      .map((_, index) => index)
      .sort((a, b) => spans[b][1] - spans[b][0] - (spans[a][1] - spans[a][0]));
    for (const index of byLength) owner.fill(index, spans[index][0], spans[index][1]);
    const [from, to] = slice || [-1, -1];
    let start = 0;
    let first = null;
    for (let i = 1; i <= text.length; i++) {
      if (i < text.length && owner[i] === owner[start] && i !== from && i !== to)
        continue;
      const span = owner[start] < 0 ? null : spans[owner[start]];
      const el = node(span ? "mark" : "span", text.slice(start, i));
      if (span) {
        const name = FIELD_NAMES[span[2]] || span[2];
        el.title = name;
        if (name === activeField) el.className = "active";
      }
      if (start >= from && start < to) {
        el.classList.add("in-slice");
        first ||= el;
      }
      box.append(el);
      start = i;
    }
    box.scrollTop = first ? first.offsetTop - box.offsetTop - 8 : 0;
  }

  function targetLabel(target) {
    const match = /publication\/\d+-(\d{4})/.exec(target);
    return match ? match[1] : "Seite insgesamt";
  }

  async function drawWorks(unit, rec) {
    let works = null;
    try {
      works = await loadWorks();
    } catch {
      // Without works.json the page keeps the plain list of its proposals.
    }
    if (current !== unit) return;
    const page = data.wiki.id[unit];
    if (!works?.detail[page]) return drawLinks(unit, rec);
    const box = els.links;
    const legend = node("p", undefined, "work-summary");
    legend.append(...summary(works, page));
    const figure = node("div", undefined, "timeline-figure");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("class", "timeline");
    svg.setAttribute("tabindex", "0");
    svg.setAttribute("role", "application");
    svg.setAttribute(
      "aria-label",
      "Zeitleiste der Publikationen, eine Bahn je Sprache. Pfeiltasten wählen eine Marke.",
    );
    figure.append(svg);
    const marked = node("div", undefined, "mark-detail");
    marked.setAttribute("aria-live", "polite");
    const block = node("div", undefined, "unit-works");
    block.append(legend, figure, marked);
    box.replaceChildren(block);
    const links = {
      printLink(id, text) {
        const index = printIndex.get(id);
        if (index === undefined) return node("span", text);
        const button = node("button", text);
        button.type = "button";
        button.onclick = () => onUnit(wikiCount + index);
        return button;
      },
      choose: (key) => timeline.choose(key, true),
    };
    // The detail has room beside the text, so a page with few languages gets taller lanes.
    const timeline = createTimeline(svg, works, {
      lane: 40,
      onChoose(mark) {
        const pub =
          mark?.type === "pub"
            ? rec.publications.find((p) => p.id === PUBLICATION + mark.key)
            : null;
        slice = Number.isInteger(pub?.start) ? [pub.start, pub.end] : null;
        drawText(rec);
        markDetail(marked, works, page, mark, links);
      },
    });
    timeline.show(page);
    markDetail(marked, works, page, null, links);
    relink = () => timeline.redraw();
  }

  function drawLinks(unit, rec) {
    const box = els.links;
    box.replaceChildren();
    relink = () => {};
    const left = [];
    const right = [];
    const proposals = rec.proposals;
    if (isWiki(unit)) {
      for (const pub of rec.publications)
        left.push({
          key: pub.id,
          text: [pub.year, pub.label].filter(Boolean).join(", "),
          act: () => {
            slice = Number.isInteger(pub.start) ? [pub.start, pub.end] : null;
            drawText(rec);
          },
        });
      if (proposals.some((p) => !left.some((item) => item.key === p.target)))
        left.push({ key: "page", text: "Seite insgesamt" });
    } else {
      for (const target of new Set(proposals.map((p) => p.target))) {
        const page = proposals.find((p) => p.target === target).page;
        const index = wikiIndex.get(page);
        left.push({
          key: target,
          text:
            targetLabel(target) +
            ", " +
            (index === undefined ? "Wiki-Seite " + page : data.wiki.title[index]),
          act: index === undefined ? null : () => onUnit(index),
        });
      }
    }
    for (const id of new Set(proposals.map((p) => p.print))) {
      const index = printIndex.get(id);
      right.push({
        key: id,
        text: [
          SOURCES[1 + data.print.volume[index]],
          data.print.address[index],
          data.print.year[index],
          data.print.title[index],
        ]
          .filter(Boolean)
          .join(", "),
        act: isWiki(unit) ? () => onUnit(wikiCount + index) : null,
      });
    }
    const edges = proposals.map((proposal) => [
      left.some((item) => item.key === proposal.target) ? proposal.target : "page",
      proposal.print,
    ]);
    if (!proposals.length)
      box.append(
        node(
          "p",
          isWiki(unit)
            ? "Kein Druckobjekt ist für diese Seite vorgeschlagen."
            : "Für dieses Druckobjekt ist kein Wiki-Ziel vorgeschlagen.",
        ),
      );
    if (!left.length) return;
    const grid = node("div", undefined, "links");
    const columns = [
      [isWiki(unit) ? "Publikationen der Seite" : "Vorgeschlagene Wiki-Ziele", left],
      [right.length ? "Druckobjekte, vorgeschlagen" : "", right],
    ].map(([heading, items]) => {
      const column = node("div");
      if (heading) column.append(node("p", heading, "links-heading"));
      const list = node("ul");
      for (const item of items) {
        const entry = node("li");
        const control = node(item.act ? "button" : "span", item.text);
        if (item.act) {
          control.type = "button";
          control.onclick = item.act;
        }
        control.dataset.key = item.key;
        entry.append(control);
        list.append(entry);
      }
      column.append(list);
      return column;
    });
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    grid.append(columns[0], svg, columns[1]);
    box.append(grid);
    relink = () => {
      const frame = svg.getBoundingClientRect();
      svg.replaceChildren();
      const unique = [...new Set(edges.map((edge) => edge.join("\n")))];
      for (const [a, b] of unique.map((edge) => edge.split("\n"))) {
        const from = columns[0].querySelector(`[data-key="${CSS.escape(a)}"]`);
        const to = columns[1].querySelector(`[data-key="${CSS.escape(b)}"]`);
        if (!from || !to) continue;
        const fromBox = from.getBoundingClientRect();
        const toBox = to.getBoundingClientRect();
        const line = document.createElementNS(svg.namespaceURI, "line");
        line.setAttribute("x1", 0);
        line.setAttribute("y1", fromBox.top + fromBox.height / 2 - frame.top);
        line.setAttribute("x2", frame.width);
        line.setAttribute("y2", toBox.top + toBox.height / 2 - frame.top);
        svg.append(line);
      }
    };
    relink();
  }

  return { show, record, relink: () => relink() };
}
