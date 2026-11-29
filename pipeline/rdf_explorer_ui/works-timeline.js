// Timeline of the publications of one Wiki page, shared by werke.html and the
// unit detail of the dashboard dialog and bestand.html. One lane per language,
// a filled dot per publication, a dashed ring where a print object is proposed
// for it, a dashed arc between publications that share a print object, hollow
// diamonds for translation statements and dashed squares for print objects
// proposed for the whole page. Publications, translation statements and print
// objects stay separate units; an object proposed for several publications
// keeps one ring per proposal, joined by an arc, so it is never counted twice.
//
// Interface:
//   loadWorks()                    works.json, fetched once per page on demand
//   createTimeline(svg, data, { onChoose, lane })
//                                  draws into an <svg> at the width of its parent,
//                                  each lane at least `lane` px high (default 24);
//                                  .show(page, markKey) draws a page, .choose(key)
//                                  selects a mark and calls onChoose(mark),
//                                  .redraw() follows a resize, .mark() is the
//                                  current mark; pointer and arrow keys choose
//   summary(data, page)            the count line, which is also the legend
//   markDetail(box, data, page, mark, { printLink, choose })
//                                  values of a mark and its proposed print objects;
//                                  printLink(id, text) returns the element for one
//                                  object, choose(key) selects another mark
//   strip(data, page)              a small tick strip on the shared year axis
export const PUBLICATION = "klawiter:publication/";
const SVG = "http://www.w3.org/2000/svg";
const count = new Intl.NumberFormat("de");
const VOLUMES = { I: "Hauptband", A1: "Addendum I", A2: "Addendum II" };
const PRINT_TYPES = {
  collection_contribution: "Beitrag in Sammelwerk",
  periodical_contribution: "Beitrag in Periodikum",
  book_edition: "Buchausgabe",
  holding: "Bestandsnachweis",
  reference: "Verweis",
};
const FIELDS = {
  extent: "Umfang",
  place: "Ort",
  publisher: "Verlag",
  year: "Jahr",
  title: "Titel",
  series: "Reihe",
};
const PRINT_LANE = "\u0000print";
const STEP = 9;

let languageNames = null;
try {
  languageNames = new Intl.DisplayNames(["de"], { type: "language" });
} catch {
  // Without display names the source label of the language stands.
}

export function languageName(code, label) {
  if (!code) return "Ohne Sprache";
  try {
    const name = languageNames?.of(code);
    if (name && name !== code) return name;
  } catch {
    // A source label that is no language code stays as it is.
  }
  return label || code;
}

export const plural = (n, one, many) => `${count.format(n)} ${n === 1 ? one : many}`;
// Source values such as "368/(3)p." end in their own full stop.
const sentence = (parts) =>
  parts
    .filter(Boolean)
    .map((part) => String(part).replace(/\.$/, ""))
    .join(". ") + ".";

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function svg(tag, attrs, parent) {
  const el = document.createElementNS(SVG, tag);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  parent?.append(el);
  return el;
}

let works = null;
export function loadWorks(url = "works.json") {
  works ||= fetch(url).then((response) => {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  });
  // A failed load may be retried on the next request.
  works.catch(() => (works = null));
  return works;
}

export function strip(data, page) {
  const [minYear, maxYear] = data.range;
  const box = svg("svg", {
    class: "strip",
    viewBox: `0 0 ${maxYear - minYear + 1} 10`,
    preserveAspectRatio: "none",
    "aria-hidden": "true",
  });
  const pubs = data.detail[page].pubs.filter((pub) => pub.year !== null);
  // Proposed ticks are drawn last so a shared year shows the proposal.
  pubs.sort((a, b) => a.print.length - b.print.length);
  for (const pub of pubs)
    svg(
      "rect",
      {
        x: pub.year - minYear,
        y: 0,
        width: 1,
        height: 10,
        class: pub.print.length ? "proposed" : "pub",
      },
      box,
    );
  return box;
}

export function summary(data, page) {
  const detail = data.detail[page];
  const withPrint = detail.pubs.filter((pub) => pub.print.length);
  const objects = new Set(withPrint.flatMap((pub) => pub.print));
  const shared = [...objects].filter(
    (id) => detail.pubs.filter((pub) => pub.print.includes(id)).length > 1,
  );
  const parts = [
    node("span", "Publikation im Wiki", "key key-pub"),
    node(
      "span",
      `Druckobjekt vorgeschlagen: ${plural(withPrint.length, "Publikation", "Publikationen")}, ` +
        plural(objects.size, "Druckobjekt", "Druckobjekte") +
        (shared.length
          ? `, davon ${count.format(shared.length)} für mehrere Publikationen, durch Bögen verbunden`
          : ""),
      "key key-proposed",
    ),
  ];
  if (detail.statements.length)
    parts.push(
      node(
        "span",
        `Übersetzungsangabe: ${count.format(detail.statements.length)}`,
        "key key-statement",
      ),
    );
  if (detail.pagePrint.length)
    parts.push(
      node(
        "span",
        `Druckobjekt für die ganze Seite: ${count.format(detail.pagePrint.length)}`,
        "key key-page",
      ),
    );
  return parts;
}

export function createTimeline(box, data, { onChoose = () => {}, lane: minLane = 24 } = {}) {
  let page = null;
  let current = null;
  let marks = [];
  let lanes = [];

  function collect() {
    const detail = data.detail[page];
    const items = [];
    for (const pub of detail.pubs)
      items.push({
        type: "pub",
        key: pub.id.replace(PUBLICATION, ""),
        year: pub.year,
        lane: pub.lang || "",
        label: pub.language,
        item: pub,
      });
    detail.statements.forEach((statement, index) =>
      items.push({
        type: "statement",
        key: "u" + index,
        year: statement.year,
        lane: statement.lang || "",
        label: statement.language,
        item: statement,
      }),
    );
    for (const id of detail.pagePrint)
      items.push({
        type: "page",
        key: "d" + id,
        year: data.print[id]?.year ?? null,
        lane: PRINT_LANE,
        item: id,
      });
    const byLane = new Map();
    for (const mark of items) {
      if (!byLane.has(mark.lane))
        byLane.set(mark.lane, {
          key: mark.lane,
          label:
            mark.lane === PRINT_LANE ? "Druck, nur Seite" : languageName(mark.lane, mark.label),
          marks: [],
        });
      byLane.get(mark.lane).marks.push(mark);
    }
    const rank = (lane) => (lane.key === PRINT_LANE ? 2 : lane.key === "" ? 1 : 0);
    lanes = [...byLane.values()].sort(
      (a, b) =>
        rank(a) - rank(b) ||
        b.marks.length - a.marks.length ||
        a.label.localeCompare(b.label, "de"),
    );
    marks = items;
  }

  function draw() {
    if (page === null) return;
    const width = box.parentElement.clientWidth;
    if (!width) return;
    collect();
    box.replaceChildren();
    const narrow = width < 560;
    const labelWidth = narrow ? 86 : 136;
    const years = marks.filter((m) => m.year !== null).map((m) => m.year);
    const undated = years.length < marks.length;
    const first = years.length ? Math.min(...years) : 0;
    const last = years.length ? Math.max(...years) : 0;
    const noYearWidth = undated ? 70 : 0;
    const x0 = labelWidth + 12;
    const x1 = width - noYearWidth - 14;
    const spanYears = last - first + 1;
    const x = (year) =>
      year === null
        ? width - noYearWidth / 2 - 4
        : x0 + ((year - first + 0.5) / spanYears) * (x1 - x0);

    let top = 22;
    for (const lane of lanes) {
      const stacks = new Map();
      for (const mark of lane.marks) {
        const slot = mark.year ?? "none";
        const index = stacks.get(slot) || 0;
        stacks.set(slot, index + 1);
        mark.stack = index;
      }
      const height = Math.max(minLane, Math.max(...stacks.values()) * STEP + 12);
      lane.top = top;
      lane.height = height;
      for (const mark of lane.marks) {
        mark.x = x(mark.year);
        mark.y =
          top + height / 2 + (mark.stack - (stacks.get(mark.year ?? "none") - 1) / 2) * STEP;
      }
      top += height;
    }
    const total = top + 4;
    box.setAttribute("viewBox", `0 0 ${width} ${total}`);
    box.setAttribute("height", total);

    // Axis: the smallest of these steps that keeps labels 80 px apart, with an
    // unlabelled grid line halfway between two labels.
    if (years.length) {
      const perYear = (x1 - x0) / spanYears;
      const step = [1, 2, 5, 10, 20, 50, 100].find((s) => s * perYear >= 80) || 100;
      const axis = svg("g", { class: "tick" }, box);
      const half = step % 2 ? step : step / 2;
      // The first and last year are always labelled; a step label too close
      // to either of them gives way.
      const labelled = first === last ? [first] : [first, last];
      for (let year = Math.ceil(first / half) * half; year <= last; year += half) {
        const at = x(year);
        svg("line", { x1: at, x2: at, y1: 16, y2: total - 4 }, axis);
        if (year % step === 0 && labelled.every((end) => Math.abs(x(end) - at) >= 40))
          labelled.push(year);
      }
      for (const year of labelled)
        svg("text", { x: x(year), y: 12, "text-anchor": "middle" }, box).textContent = year;
    }
    if (undated)
      svg(
        "text",
        { x: width - noYearWidth / 2 - 4, y: 12, "text-anchor": "middle" },
        box,
      ).textContent = "ohne Jahr";

    for (const lane of lanes) {
      svg(
        "line",
        {
          class: "lane-rule",
          x1: 0,
          x2: width,
          y1: lane.top + lane.height,
          y2: lane.top + lane.height,
        },
        box,
      );
      const chars = Math.floor(labelWidth / 6.6);
      const label =
        lane.label.length > chars ? lane.label.slice(0, chars - 1) + "…" : lane.label;
      const text = svg(
        "text",
        { class: "lane-label", x: 0, y: lane.top + lane.height / 2 + 4 },
        box,
      );
      text.textContent = label;
      if (label !== lane.label) svg("title", {}, text).textContent = lane.label;
    }

    // One arc between consecutive proposals of the same print object.
    const shares = svg("g", {}, box);
    const objects = new Map();
    for (const mark of marks)
      if (mark.type === "pub")
        for (const id of mark.item.print) {
          if (!objects.has(id)) objects.set(id, []);
          objects.get(id).push(mark);
        }
    for (const [id, linked] of objects) {
      if (linked.length < 2) continue;
      linked.sort((a, b) => a.x - b.x || a.y - b.y);
      for (let i = 1; i < linked.length; i++) {
        const [a, b] = [linked[i - 1], linked[i]];
        const lift = 10 + Math.min(26, Math.abs(b.x - a.x) / 4);
        svg(
          "path",
          {
            class: "share",
            "data-print": id,
            "data-from": a.key,
            "data-to": b.key,
            d: `M${a.x},${a.y} Q${(a.x + b.x) / 2},${Math.min(a.y, b.y) - lift} ${b.x},${b.y}`,
          },
          shares,
        );
      }
    }

    for (const mark of marks) {
      const group = svg("g", { class: "mark", "data-key": mark.key }, box);
      svg("circle", { class: "hit", cx: mark.x, cy: mark.y, r: 9 }, group);
      if (mark.type === "pub") {
        svg("circle", { class: "pub", cx: mark.x, cy: mark.y, r: 4.2 }, group);
        if (mark.item.print.length)
          svg("circle", { class: "ring", cx: mark.x, cy: mark.y, r: 7.2 }, group);
      } else if (mark.type === "statement") {
        const s = 4.6;
        svg(
          "path",
          {
            class: "statement",
            d: `M${mark.x},${mark.y - s} L${mark.x + s},${mark.y} L${mark.x},${mark.y + s} L${mark.x - s},${mark.y} Z`,
          },
          group,
        );
      } else {
        svg(
          "rect",
          { class: "page-print", x: mark.x - 4.5, y: mark.y - 4.5, width: 9, height: 9 },
          group,
        );
      }
    }
    highlight();
  }

  function highlight() {
    box.querySelector(".selected")?.remove();
    const mark = marks.find((m) => m.key === current);
    const active = new Set(
      mark?.type === "pub" ? mark.item.print : mark?.type === "page" ? [mark.item] : [],
    );
    for (const path of box.querySelectorAll(".share"))
      path.classList.toggle("active", active.has(path.dataset.print));
    if (mark) svg("circle", { class: "selected", cx: mark.x, cy: mark.y, r: 10.5 }, box);
  }

  function choose(key, focus) {
    current = key;
    highlight();
    onChoose(marks.find((m) => m.key === key) || null);
    if (focus) box.focus({ preventScroll: true });
  }

  box.addEventListener("click", (event) => {
    const mark = event.target.closest(".mark");
    if (mark) choose(mark.dataset.key, true);
  });
  box.addEventListener("keydown", (event) => {
    const keys = ["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Home", "End"];
    if (!keys.includes(event.key) || !marks.length) return;
    event.preventDefault();
    const order = (a, b) => a.x - b.x || a.y - b.y;
    const at = marks.find((m) => m.key === current);
    if (!at) return choose(lanes[0].marks.toSorted(order)[0].key);
    const laneIndex = lanes.findIndex((lane) => lane.key === at.lane);
    const row = lanes[laneIndex].marks.toSorted(order);
    const index = row.indexOf(at);
    let next = at;
    if (event.key === "ArrowLeft") next = row[Math.max(0, index - 1)];
    if (event.key === "ArrowRight") next = row[Math.min(row.length - 1, index + 1)];
    if (event.key === "Home") next = row[0];
    if (event.key === "End") next = row.at(-1);
    if (event.key === "ArrowUp" || event.key === "ArrowDown") {
      const lane = lanes[laneIndex + (event.key === "ArrowUp" ? -1 : 1)];
      if (lane)
        next = lane.marks.reduce((best, m) =>
          Math.abs(m.x - at.x) < Math.abs(best.x - at.x) ? m : best,
        );
    }
    choose(next.key);
  });

  return {
    show(id, key = null) {
      page = id;
      current = key;
      draw();
    },
    choose,
    redraw: draw,
    mark: () => marks.find((m) => m.key === current) || null,
  };
}

function printItem(data, page, id, here, { printLink, choose }) {
  const object = data.print[id] || { claims: [] };
  const item = node("li");
  // An unnumbered entry has no compiler address, only its position identifier.
  item.append(
    printLink(
      id,
      !object.volume
        ? id
        : object.address
          ? `${VOLUMES[object.volume]} ${object.address}`
          : `${VOLUMES[object.volume]}, ohne Nummer (${id})`,
    ),
  );
  const facts = [
    object.year ? `erstes Impressum ${object.year}` : "ohne gelesenes Jahr",
    PRINT_TYPES[object.type],
    object.title ? `Titel „${object.title}“` : "",
  ].filter(Boolean);
  item.append(`, ${facts.join(", ")}.`);
  const claim = object.claims.find((c) => c.target === here);
  if (claim?.fields.length)
    item.append(` Übereinstimmung in ${claim.fields.map((f) => FIELDS[f] || f).join(", ")}.`);
  const elsewhere = object.claims.filter((c) => c.target !== here);
  const onPage = elsewhere.filter((c) => c.page === page);
  if (onPage.length) {
    item.append(" Auch vorgeschlagen für ");
    onPage.forEach((c, index) => {
      if (index) item.append(", ");
      const key = c.target.startsWith(PUBLICATION) ? c.target.replace(PUBLICATION, "") : "d" + id;
      const pub = data.detail[page].pubs.find((p) => p.id === c.target);
      const button = node(
        "button",
        pub ? `die Publikation ${pub.year ?? "ohne Jahr"}` : "die ganze Seite",
      );
      button.type = "button";
      button.addEventListener("click", () => choose(key));
      item.append(button);
    });
    item.append(".");
  }
  const others = new Set(elsewhere.filter((c) => c.page !== page).map((c) => c.target)).size;
  if (others)
    item.append(
      ` ${others === 1 ? "Ein weiteres Ziel" : count.format(others) + " weitere Ziele"} auf anderen Seiten.`,
    );
  return item;
}

export function markDetail(box, data, page, mark, links) {
  if (!mark) {
    box.replaceChildren(
      node(
        "p",
        "Eine Marke wählen, um die Werte der Publikation und die vorgeschlagenen Druckobjekte zu sehen.",
        "muted",
      ),
    );
    return;
  }
  const head = node("p");
  if (mark.type === "pub") {
    const pub = mark.item;
    head.append(node("strong", String(pub.year ?? "ohne Jahr")), " ");
    const imprint = [pub.publisher, pub.places.join(", ")].filter(Boolean).join(", ");
    head.append(
      sentence([pub.title, languageName(pub.lang, pub.language), imprint, pub.edition, pub.extent]),
    );
    box.replaceChildren(head);
    if (!pub.print.length) {
      box.append(node("p", "Kein Druckobjekt vorgeschlagen.", "muted"));
      return;
    }
    const list = node("ul");
    list.setAttribute("aria-label", "Vorgeschlagene Druckobjekte");
    for (const id of pub.print) list.append(printItem(data, page, id, PUBLICATION + mark.key, links));
    box.append(list);
  } else if (mark.type === "statement") {
    const s = mark.item;
    head.append(node("strong", String(s.year ?? (s.yearRaw || "ohne Jahr"))), " ");
    head.append(
      sentence([
        s.title,
        languageName(s.lang, s.language),
        [s.place, s.publisher].filter(Boolean).join(", "),
        s.translator ? `übersetzt von ${s.translator}` : "",
      ]),
    );
    box.replaceChildren(
      head,
      node(
        "p",
        "Übersetzungsangabe der Seite. Für sie schlägt die Konkordanz keine Druckobjekte vor.",
        "muted",
      ),
    );
  } else {
    head.append(
      node("strong", "Druckobjekt"),
      " der ganzen Seite vorgeschlagen, ohne dass eine Publikation genannt ist.",
    );
    const list = node("ul");
    list.append(printItem(data, page, mark.item, "klawiter:entry/" + page, links));
    box.replaceChildren(head, list);
  }
}
