// Proposal network: connected groups (components) over print objects and Wiki
// targets. At rest the page shows one total, a key of two icons and the main
// figure: every group as a small figure by class, from pairs to tangles, under
// a class icon, and the large group as a disc of the same area per node, cut
// into strips by Wiki page (network-figure.js). Every other number lies in a
// tooltip or appears on a choice. Choosing the large group opens a panel
// beside the disc with what holds it together; each cause fills the share of
// its print objects in every strip. A group or a strip opens below as print
// objects left and Wiki targets right, led by the pages and print objects that
// bind the group. Groups, print objects, targets and Wiki pages are counted
// apart and never added. The interface says "Gruppe"; the address keeps
// `komponente`.
import { AREA_RULE, CLASSES, GIANT, STRIP_RULE, TARGET_RULE, createFigure, iconSvg, prepare } from "./network-figure.js";

const $ = (id) => document.getElementById(id);
const count = new Intl.NumberFormat("de");
const UNITS = {
  komponenten: ["components", "Gruppe", "Gruppen"],
  druckobjekte: ["print", "Druckobjekt", "Druckobjekte"],
  ziele: ["targets", "Wiki-Ziel", "Wiki-Ziele"],
  seiten: ["pages", "Wiki-Seite", "Wiki-Seiten"],
};
const STATES = [
  "Eine Publikation",
  "Eine Seite insgesamt",
  "Seite und eine ihrer Publikationen",
  "Mehrere Publikationen einer Seite",
  "Mehrere Wiki-Seiten",
];
const VOLUMES = { I: "Hauptband", A1: "Addendum I", A2: "Addendum II" };
const FIELDS = {
  place: "Ort",
  publisher: "Verlag",
  extent: "Umfang",
  translator: "Übersetzer",
};
// What holds a group together, counted per print object from its proposals.
// The three can overlap: one print object may be all of them.
const CAUSES = [
  {
    icon: "bridge",
    label: "für mehrere Wiki-Seiten",
    tip: "Ein solches Druckobjekt kettet die Seiten seiner Ziele aneinander",
  },
  {
    icon: "whole",
    label: "nur für ganze Wiki-Seiten",
    tip: "Vorschlag für eine Seite als Ganzes statt für eine ihrer Publikationen, so sammeln sich viele Druckobjekte an einer Seite",
  },
  {
    icon: "editions",
    label: "für mehrere Publikationen einer Seite",
    tip: "Das Druckobjekt steht zwischen konkurrierenden Ausgaben derselben Seite",
  },
];
// A component above either bound opens page by page instead of all at once.
const LARGE_PAGES = 6;
const LARGE_PRINT = 60;
const NEIGHBOURS = 10;
const EDGE_STEP = 15;
// Pages and print objects named at the head of an opened group.
const BINDS = 6;
// The three parts of the total; a Wiki page takes the most tangled part it touches.
const PARTS = ["Paare", "kleine Gruppen", "große Gruppe"];
const partOf = (cls) => (cls === GIANT ? 2 : cls === 0 ? 0 : 1);

function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
const plural = (n, [, one, many]) => count.format(n) + " " + (n === 1 ? one : many);
const lowerFirst = (text) => text[0].toLowerCase() + text.slice(1);

load();

async function load() {
  try {
    const response = await fetch("network.json");
    if (!response.ok) throw new Error(response.status);
    init(await response.json());
  } catch (error) {
    console.error(error);
    $("net-status").textContent = "Das Vorschlagsnetz konnte nicht geladen werden.";
  }
}

function init(data) {
  const printCount = data.print.id.length;
  const targetCount = data.targets.iri.length;
  const componentOf = { print: new Int32Array(printCount), targets: new Int32Array(targetCount) };
  data.components.forEach((c, index) => {
    for (const p of c.print) componentOf.print[p] = index;
    for (const t of c.targets) componentOf.targets[t] = index;
  });
  const edgesOf = { print: new Map(), targets: new Map() };
  for (const edge of data.edges) {
    for (const [side, key] of [
      ["print", edge[0]],
      ["targets", edge[1]],
    ]) {
      if (!edgesOf[side].has(key)) edgesOf[side].set(key, []);
      edgesOf[side].get(key).push(edge);
    }
  }
  const byId = new Map(data.components.map((c, index) => [c.id, index]));
  const printIndex = new Map(data.print.id.map((id, index) => [id, index]));
  const targetIndex = new Map(data.targets.iri.map((iri, index) => [iri, index]));
  const prep = prepare(data);

  const params = new URLSearchParams(location.search);
  const pickIndex = (value, length) => {
    const n = Number(value);
    return value !== null && value !== "" && Number.isInteger(n) && n >= 0 && n < length ? n : null;
  };
  // `form` is the figure class (0 to 3 the shapes, 4 the very large component),
  // `ziele` the Wiki-side class. The chosen cause stays out of the address,
  // since it only shades the disc.
  const view = {
    shape: pickIndex(params.get("form"), CLASSES.length),
    state: pickIndex(params.get("ziele"), STATES.length),
    component: null,
    expanded: [],
    edges: EDGE_STEP,
    cause: 0,
    preview: null,
  };
  // A print object identifier opens the component that holds it.
  const wanted = params.get("komponente");
  if (wanted !== null) {
    const index = byId.get(wanted) ?? componentOf.print[printIndex.get(wanted)];
    if (printIndex.has(wanted) || byId.has(wanted)) view.component = index;
  }
  if (view.component !== null)
    view.expanded = (params.get("seiten") || "")
      .split(".")
      .map(Number)
      .filter((page) => data.components[view.component].pages.includes(page));

  const pageTitle = (page) => data.pages[page]?.title ?? "Wiki-Seite " + page;
  const volumeOf = (id) => VOLUMES[id.split("/")[0]] ?? "";
  const whole = (t) => data.targets.iri[t].startsWith("klawiter:entry/");
  const targetLabel = (t) => {
    const iri = data.targets.iri[t];
    if (whole(t)) return "Seite insgesamt";
    const pub = data.pages[data.targets.page[t]]?.publications.find(([id]) => id === iri);
    return pub?.[1] || iri.replace(/^klawiter:publication\//, "");
  };
  const fieldText = (evidence) =>
    evidence.map(([fields]) => data.fieldSets[fields].map((f) => FIELDS[f] ?? f).join(", ")).join(" oder ");
  const ruleText = (evidence) => [...new Set(evidence.map(([, rule]) => data.rules[rule]))].join(", ");
  const bestand = (kind, key) => "bestand.html?einheit=" + encodeURIComponent(kind + key);

  function href(change) {
    const next = { ...view, ...change };
    const url = new URLSearchParams();
    if (next.shape !== null) url.set("form", next.shape);
    if (next.state !== null) url.set("ziele", next.state);
    if (next.component !== null) {
      url.set("komponente", data.components[next.component].id);
      if (next.expanded.length) url.set("seiten", next.expanded.join("."));
    }
    const query = url.toString();
    return location.pathname + (query ? "?" + query : "");
  }
  function go(change, focusId) {
    Object.assign(view, change);
    hideTip();
    history.replaceState(null, "", href({}));
    render();
    if (focusId) $(focusId)?.focus({ preventScroll: true });
  }
  // Links carry the full state, so they open in a new tab as well.
  function stateLink(text, change, id) {
    const link = node("a", text);
    link.href = href(change);
    if (id) link.id = id;
    link.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
      event.preventDefault();
      go(change, id);
    });
    return link;
  }

  const tip = $("net-tip");
  function showTip(target, lines) {
    tip.replaceChildren(...lines.map((line, index) => node(index ? "span" : "strong", line)));
    tip.hidden = false;
    const box = target.getBoundingClientRect();
    const left = Math.min(box.left, innerWidth - tip.offsetWidth - 6);
    let top = box.bottom + 8;
    if (top + tip.offsetHeight > innerHeight - 4) top = box.top - tip.offsetHeight - 8;
    tip.style.left = Math.max(4, left) + "px";
    tip.style.top = Math.max(4, top) + "px";
  }
  const hideTip = () => (tip.hidden = true);
  // A tooltip opens on pointer, keyboard focus and tap; `lines` may be a function
  // so the text follows the state. A tap on an element without its own action
  // toggles the tooltip.
  function tipOn(el, lines, tap = true) {
    const show = () => showTip(el, typeof lines === "function" ? lines() : lines);
    el.addEventListener("pointerenter", show);
    el.addEventListener("focus", show);
    el.addEventListener("pointerleave", hideTip);
    el.addEventListener("blur", hideTip);
    if (tap) el.addEventListener("click", () => (tip.hidden ? show() : hideTip()));
    return el;
  }
  // An icon in place of a word: focusable, named, with its tooltip. `text`
  // adds a short visible figure beside the icon.
  function chip(icon, lines, text) {
    const el = node("span", undefined, "net-chip");
    el.tabIndex = 0;
    el.setAttribute("role", "img");
    const all = () => (typeof lines === "function" ? lines() : lines);
    el.setAttribute("aria-label", all().join(", "));
    el.append(iconSvg(icon));
    if (text !== undefined) el.append(node("span", text));
    return tipOn(el, all);
  }
  function iconButton(icon, label, lines, action) {
    const button = node("button", undefined, "net-icon-button");
    button.type = "button";
    button.setAttribute("aria-label", label);
    button.append(iconSvg(icon));
    button.addEventListener("click", action);
    return tipOn(button, [label, ...lines], false);
  }

  const inState = (comp) => view.state === null || data.states[view.state] === comp.state;
  const inClass = (comp) => view.shape === null || comp.cls === view.shape;
  // Each unit is summed on its own over the components of one class.
  function sums(members) {
    return [
      plural(members.length, UNITS.komponenten),
      plural(
        members.reduce((n, c) => n + c.prints.length, 0),
        UNITS.druckobjekte,
      ) +
        ", " +
        plural(
          members.reduce((n, c) => n + c.targets.length, 0),
          UNITS.ziele,
        ),
    ];
  }
  const giant = prep.comps.find((c) => c.cls === GIANT);

  // The print objects that hold a group together, counted from its proposals:
  // those proposed for several pages (bridges), those proposed only for whole
  // pages (which gather many print objects on one page), and those proposed
  // for several publications of one page. One flag list per cause.
  function flags(p) {
    const edges = edgesOf.print.get(p);
    const pages = new Set(edges.map(([, t]) => data.targets.page[t]));
    const perPage = new Map();
    for (const [, t] of edges)
      if (!whole(t)) perPage.set(data.targets.page[t], (perPage.get(data.targets.page[t]) || 0) + 1);
    return [pages.size > 1, edges.every(([, t]) => whole(t)), [...perPage.values()].some((n) => n > 1)];
  }
  function binding(c) {
    const bridges = [];
    const causes = [0, 0, 0];
    for (const p of c.print) {
      const f = flags(p);
      f.forEach((on, i) => (causes[i] += on ? 1 : 0));
      if (f[0]) bridges.push([p, new Set(edgesOf.print.get(p).map(([, t]) => data.targets.page[t])).size]);
    }
    bridges.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
    return { bridges, causes };
  }
  // Per cause, the print objects of the large group by primary page, for the strip fill.
  const causeByPage = CAUSES.map(() => new Map());
  const giantCauses = giant ? binding(data.components[giant.index]).causes : [0, 0, 0];
  if (giant)
    for (const p of giant.prints)
      flags(p).forEach((on, i) => {
        if (on) causeByPage[i].set(data.print.page[p], (causeByPage[i].get(data.print.page[p]) || 0) + 1);
      });
  const shownCause = () => view.preview ?? (view.shape === GIANT ? view.cause : null);
  const stripCause = (strip, cause) =>
    (strip.page === null ? strip.ids : [strip.page]).reduce((n, page) => n + (causeByPage[cause].get(page) || 0), 0);

  const figure = createFigure($("net-figure"), prep, {
    label:
      "Alle Gruppen von Vorschlägen als Figuren, Druckobjekte links, Wiki-Ziele rechts, von Paaren bis Knäueln, " +
      "die große Gruppe als Scheibe in Streifen je Wiki-Seite. " +
      "Pfeiltasten wechseln, Eingabe wählt eine Klasse oder öffnet eine Gruppe.",
    icons: true,
    // The three parts of the page's question, each named once above its first icon.
    captions: { 0: "Paare", 1: "kleine Gruppen", [GIANT]: "große Gruppe" },
    href: (comp) => href({ component: comp.index, expanded: [] }),
    open: (comp) => openGroup(comp.index, []),
    strips: {
      shown: 20,
      names: (width) => (width < 600 ? 3 : 6),
      counts: false,
      restLabel: false,
      labelWidth: (width) => (width < 600 ? 120 : Math.min(230, width * 0.22)),
      href: (comp, strip) => href({ component: comp.index, expanded: strip.page === null ? [] : [strip.page] }),
      open: (comp, strip) => openGroup(comp.index, strip.page === null ? [] : [strip.page]),
      current: (comp, strip) => comp.index === view.component && strip.page !== null && view.expanded.includes(strip.page),
      share: (comp, strip) => (shownCause() === null ? null : stripCause(strip, shownCause()) / strip.count),
      describe: (comp, strip) => [
        strip.title,
        plural(strip.count, UNITS.druckobjekte) + " der großen Gruppe von " + count.format(comp.prints.length),
        ...(shownCause() === null
          ? []
          : [count.format(stripCause(strip, shownCause())) + " davon " + CAUSES[shownCause()].label + ", gefüllt"]),
        ...(strip.untitled ? [plural(strip.untitled, UNITS.druckobjekte) + " ohne gelesenen Titel, hohl"] : []),
        STRIP_RULE,
        strip.page === null ? "Öffnet die große Gruppe" : "Öffnet die große Gruppe mit dieser Seite",
      ],
    },
    state: (comp) => (inClass(comp) && inState(comp) ? "on" : "out"),
    current: (comp) => comp.index === view.component,
    chosen: ([cls]) => cls === view.shape,
    toggle: ([cls]) => go({ shape: cls === view.shape ? null : cls, cause: 0, preview: null }),
    describe: (comp) => [
      comp.name,
      plural(comp.prints.length, UNITS.druckobjekte) +
        ", " +
        plural(comp.targets.length, UNITS.ziele) +
        " auf " +
        plural(comp.pages.length, UNITS.seiten),
      ...(comp.open.size ? [plural(comp.open.size, UNITS.druckobjekte) + " ohne gelesenen Titel, hohl"] : []),
      CLASSES[comp.cls].one + ", " + lowerFirst(STATES[data.states.indexOf(comp.state)]),
    ],
    describeClass: ([cls]) => [
      CLASSES[cls].label + ": " + CLASSES[cls].def,
      ...sums(prep.comps.filter((c) => c.cls === cls && inState(c))).slice(cls === GIANT ? 1 : 0),
      TARGET_RULE,
      ...(cls === GIANT ? [AREA_RULE, "Klick zeigt, was die Gruppe zusammenhält"] : []),
    ],
    tip: showTip,
    hideTip,
  });

  function openGroup(index, expanded) {
    go({ component: index, expanded }, "net-component-title");
    $("net-component").scrollIntoView({ block: "start" });
  }

  // The one total at rest; its parts in both units lie in its tooltip.
  const printParts = [0, 0, 0];
  for (const c of prep.comps) printParts[partOf(c.cls)] += c.prints.length;
  const pagePart = new Map();
  for (const c of prep.comps)
    for (const page of c.pages) pagePart.set(page, Math.max(pagePart.get(page) ?? 0, partOf(c.cls)));
  const wikiParts = [0, 0, 0];
  for (const part of pagePart.values()) wikiParts[part]++;
  const partsText = (parts) => parts.map((n, i) => PARTS[i] + " " + count.format(n)).join(", ");
  const totalText = plural(printCount, [, "vorgeschlagenes Druckobjekt", "vorgeschlagene Druckobjekte"]);
  $("net-total").textContent = totalText;
  tipOn(
    $("net-total"),
    [
      totalText,
      partsText(printParts),
      plural(pagePart.size, [, "Wiki-Seite mit Vorschlag", "Wiki-Seiten mit Vorschlag"]) + ": " + partsText(wikiParts),
      "Eine Wiki-Seite zählt beim verwickeltsten Teil, in dem eines ihrer Ziele liegt",
      plural(data.components.length, UNITS.komponenten) +
        ", " +
        plural(data.inventory - printCount, UNITS.druckobjekte) +
        " ohne Vorschlag stehen außerhalb",
    ],
    true,
  );

  // The key of the drawing: one proposal and one hollow print object.
  $("net-key").replaceChildren(
    node("span", "Druck"),
    chip("pair", [
      "Vorschlag, gestrichelt",
      "Druckobjekt links, dunkel",
      "Wiki-Ziel rechts, violett",
      TARGET_RULE,
      "Nichts ist bestätigt",
    ]),
    node("span", "Wiki"),
    chip("open", ["Hohl: Druckobjekt ohne gelesenen Titel"]),
  );
  $("net-state-icon").replaceChildren(
    chip("page", ["Wiki-Ziele", "Wählt Gruppen nach der Art ihrer Ziele", TARGET_RULE]),
  );

  // The panel beside the disc: what holds the large group together.
  const causeList = $("net-cause-list");
  const causeButtons = CAUSES.map((cause, i) => {
    const button = node("button", undefined, "net-cause-item");
    button.type = "button";
    button.append(iconSvg(cause.icon), node("span", cause.label), node("span", count.format(giantCauses[i]), "net-count-n"));
    // A bar under each cause: its print objects as a share of the large group, so the main causes stand out.
    const weight = node("span", undefined, "net-cause-weight");
    weight.style.setProperty("--share", (100 * giantCauses[i]) / (giant?.prints.length || 1) + "%");
    button.append(weight);
    tipOn(button, () => [plural(giantCauses[i], UNITS.druckobjekte) + " " + cause.label, cause.tip, "Füllt ihren Anteil in jedem Streifen"], false);
    button.addEventListener("click", () => {
      view.cause = i;
      drawCause();
    });
    for (const [type, value] of [
      ["pointerenter", i],
      ["focus", i],
      ["pointerleave", null],
      ["blur", null],
    ])
      button.addEventListener(type, () => {
        view.preview = value;
        figure.update();
      });
    causeList.append(button);
    return button;
  });
  $("net-cause-close").replaceChildren(
    iconButton("close", "Große Gruppe abwählen", [], () => go({ shape: null, preview: null })),
  );
  if (giant) {
    const share = Math.round((100 * giant.prints.length) / printCount);
    $("net-cause-share").textContent =
      // Named in words only where the share is near a half, so the wording follows the data.
      (Math.abs(share - 50) <= 5 ? "rund die Hälfte (" + share + " %)" : share + " %") + " aller vorgeschlagenen Druckobjekte";
    const opener = $("net-cause-open");
    opener.href = href({ component: giant.index, expanded: [] });
    opener.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.button) return;
      event.preventDefault();
      openGroup(giant.index, []);
    });
  }
  function drawCause() {
    const shown = Boolean(giant) && view.shape === GIANT;
    $("net-cause").hidden = !shown;
    causeButtons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === view.cause)));
    figure.update();
  }

  // The class or Wiki-side choice brings its own counts.
  function drawOverview() {
    const scope = [
      view.shape === null ? null : CLASSES[view.shape].label,
      view.state === null ? null : STATES[view.state],
    ].filter(Boolean);
    // The large group is one group, so its line names only its units.
    const parts = sums(prep.comps.filter((c) => inClass(c) && inState(c)));
    $("net-selection").textContent = scope.length
      ? scope.join(", ") + ": " + (view.shape === GIANT ? parts.slice(1) : parts).join(", ")
      : "";
    const pick = $("net-state");
    pick.replaceChildren(new Option("alle Wiki-Ziele", ""));
    STATES.forEach((label, index) => pick.add(new Option(label, index, false, index === view.state)));
    drawCause();
  }

  function componentName(c) {
    const comp = prep.comps[data.components.indexOf(c)];
    return (comp.cls === GIANT ? CLASSES[GIANT].label + ": " : "") + comp.name;
  }
  // The two marks cut across the Wiki-side classes; name them where the class does not.
  function marks(c) {
    const found = [];
    if (c.pageTarget && !["page", "page-and-publication"].includes(c.state)) found.push("mit Ziel ganze Seite");
    if (c.competing && c.state !== "competing") found.push("mit konkurrierenden Publikationen einer Seite");
    return found;
  }

  let relink = () => {};
  let highlight = () => {};
  // The drawing element persists, so its listeners are bound once.
  const keyOf = (event) => {
    const key = event.target.closest?.("[data-key]")?.dataset.key;
    return key && key[0] !== "w" ? key : null;
  };
  $("net-drawing").addEventListener("pointerover", (event) => {
    const key = keyOf(event);
    if (key) highlight(key);
  });
  $("net-drawing").addEventListener("pointerleave", () => highlight(null));
  $("net-drawing").addEventListener("focusin", (event) => highlight(keyOf(event)));

  // A print object as a node: identifier and read title, or a hollow mark
  // where no title was read.
  function printLink(p) {
    const id = data.print.id[p];
    const link = node("a", undefined, "net-node");
    link.href = bestand("p", id);
    link.title = volumeOf(id);
    const title = data.print.title[p];
    if (!title) link.classList.add("is-untitled");
    link.append(node("strong", id), node("span", title || "ohne gelesenen Titel"));
    return link;
  }

  // What binds a group of several pages: its causes as icons with counts, the
  // pages most print objects are proposed for, and the print objects proposed
  // for most pages, before the long lists of the drawing.
  function drawBinds(c, bySize, printsOfPage, large) {
    const box = $("net-binds");
    box.hidden = c.pages.length < 3;
    if (box.hidden) return box.replaceChildren();
    const { bridges, causes } = binding(c);
    const lead = node("div", undefined, "net-binds-lead");
    CAUSES.forEach((cause, i) => {
      if (causes[i])
        lead.append(chip(cause.icon, [plural(causes[i], UNITS.druckobjekte) + " " + cause.label, cause.tip], count.format(causes[i])));
    });

    const pages = node("ol", undefined, "net-binds-list");
    const most = printsOfPage.get(bySize[0]).size;
    for (const page of bySize.slice(0, BINDS)) {
      const n = printsOfPage.get(page).size;
      const targets = c.targets.filter((t) => data.targets.page[t] === page);
      const pubs = targets.filter((t) => !whole(t)).length;
      const kind = [
        targets.some(whole) ? "ganze Seite" : null,
        pubs ? plural(pubs, [, "Publikation", "Publikationen"]) : null,
      ].filter(Boolean);
      const li = node("li");
      const name = large
        ? stateLink(pageTitle(page), { expanded: [page] }, null)
        : Object.assign(node("a", pageTitle(page)), { href: bestand("w", page) });
      tipOn(name, [pageTitle(page), plural(n, UNITS.druckobjekte) + " vorgeschlagen", "Ziel: " + kind.join(" und ")], false);
      const meter = node("span", undefined, "net-meter");
      meter.style.setProperty("--share", (100 * n) / most + "%");
      li.append(name, meter, node("span", count.format(n), "net-count-n"));
      pages.append(li);
    }
    const prints = node("ol", undefined, "net-binds-list");
    for (const [p, n] of bridges.slice(0, BINDS)) {
      const li = node("li", undefined, "net-bridge");
      li.append(printLink(p), chip("bridge", ["für " + plural(n, UNITS.seiten) + " vorgeschlagen"], count.format(n)));
      prints.append(li);
    }
    const column = (icon, name, list) => {
      const div = node("div");
      const head = node("div", undefined, "net-binds-head");
      head.append(chip(icon, [name]));
      div.append(head, list);
      return div;
    };
    box.replaceChildren(
      lead,
      column("page", "Seiten mit den meisten Druckobjekten", pages),
      ...(bridges.length ? [column("bridge", "Druckobjekte für die meisten Seiten", prints)] : []),
    );
  }

  function drawComponent() {
    const panel = $("net-component");
    relink = () => {};
    highlight = () => {};
    if (view.component === null) {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    const c = data.components[view.component];
    const comp = prep.comps[view.component];
    const large = c.pages.length > LARGE_PAGES || c.print.length > LARGE_PRINT;
    const members = new Set(c.targets);
    const printsOfPage = new Map();
    for (const t of c.targets) {
      const page = data.targets.page[t];
      if (!printsOfPage.has(page)) printsOfPage.set(page, new Set());
      for (const [p] of edgesOf.targets.get(t) || []) printsOfPage.get(page).add(p);
    }
    const bySize = [...printsOfPage].sort((a, b) => b[1].size - a[1].size || a[0] - b[0]).map(([page]) => page);
    if (!large) view.expanded = [];
    else if (!view.expanded.length) view.expanded = [bySize[0]];
    const open = large ? bySize.filter((page) => view.expanded.includes(page)) : bySize;

    $("net-component-title").textContent = componentName(c);
    // The class icon carries the counts and the Wiki-side class of the group.
    $("net-component-meta").replaceChildren(
      chip(CLASSES[comp.cls].key, [
        CLASSES[comp.cls].one + ": " + CLASSES[comp.cls].def,
        plural(c.print.length, UNITS.druckobjekte) +
          ", " +
          plural(c.targets.length, UNITS.ziele) +
          " auf " +
          plural(c.pages.length, UNITS.seiten),
        [STATES[data.states.indexOf(c.state)], ...marks(c)].join(", "),
        "Nichts ist bestätigt",
      ]),
    );

    drawBinds(c, bySize, printsOfPage, large);

    const shownPrints = new Set();
    for (const page of open) for (const p of printsOfPage.get(page)) shownPrints.add(p);
    $("net-large").hidden = !large;
    if (large) {
      const pick = $("net-expand");
      pick.replaceChildren(new Option("Seite aufklappen", ""));
      for (const page of bySize)
        if (!open.includes(page))
          pick.add(new Option(pageTitle(page) + " (" + plural(printsOfPage.get(page).size, UNITS.druckobjekte) + ")", page));
      $("net-expand-icon").replaceChildren(chip("expand", ["Seite aufklappen", "Zeigt eine weitere Seite der Gruppe"]));
      const shown = $("net-shown");
      shown.textContent = count.format(open.length) + " von " + plural(c.pages.length, [, "Seite", "Seiten"]);
      shown.tabIndex = 0;
      shown.onpointerenter = shown.onfocus = () =>
        showTip(shown, ["Aufgeklappte Seiten", plural(shownPrints.size, UNITS.druckobjekte) + " gezeigt"]);
      shown.onpointerleave = shown.onblur = hideTip;
    }

    // Right side: open pages with all their publications, then neighbour pages.
    const right = [];
    for (const page of open) {
      const publications = data.pages[page]?.publications ?? [];
      const entries = publications.map(([iri]) => targetIndex.get(iri) ?? iri);
      const wholeTarget = targetIndex.get("klawiter:entry/" + page);
      if (wholeTarget !== undefined) entries.push(wholeTarget);
      for (const t of c.targets) if (data.targets.page[t] === page && !entries.includes(t)) entries.push(t);
      right.push({ page, entries });
    }
    const neighbours = new Map();
    if (large)
      for (const p of shownPrints)
        for (const [, t] of edgesOf.print.get(p))
          if (!open.includes(data.targets.page[t])) {
            const page = data.targets.page[t];
            if (!neighbours.has(page)) neighbours.set(page, new Set());
            neighbours.get(page).add(p);
          }
    const shownNeighbours = [...neighbours].sort((a, b) => b[1].size - a[1].size || a[0] - b[0]).slice(0, NEIGHBOURS);

    const drawing = $("net-drawing");
    drawing.replaceChildren();
    const leftColumn = node("div", undefined, "net-side net-prints");
    const rightColumn = node("div", undefined, "net-side");
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    const legend = node("div", undefined, "net-legend");
    legend.append(chip("pair", ["Vorschlag, gestrichelt", "Druckobjekt links, Wiki-Ziel rechts", "Nichts ist bestätigt"]));

    const rightList = node("ul");
    const rowOf = new Map();
    let row = 0;
    for (const { page, entries } of right) {
      const group = node("li", undefined, "net-page");
      const head = node("div", undefined, "net-page-head");
      const title = node("a", pageTitle(page));
      title.href = bestand("w", page);
      title.dataset.key = "w" + page;
      head.append(title);
      if (large) {
        const close = iconButton("collapse", "Zuklappen", [pageTitle(page)], () =>
          go({ expanded: view.expanded.filter((p) => p !== page) }, "net-expand"),
        );
        close.disabled = open.length === 1;
        head.append(close);
      }
      group.append(head);
      const targets = node("ul");
      for (const entry of entries) {
        const li = node("li");
        if (typeof entry === "number" && members.has(entry)) {
          const link = node("a", targetLabel(entry), "net-node");
          link.href = bestand("w", page);
          link.dataset.key = "t" + entry;
          rowOf.set("t" + entry, row++);
          li.append(link);
        } else if (typeof entry === "number") {
          const other = componentOf.targets[entry];
          li.className = "net-outside";
          const link = stateLink(targetLabel(entry), { component: other, expanded: [] });
          link.setAttribute("aria-label", targetLabel(entry) + ", in anderer Gruppe");
          link.append(iconSvg("elsewhere"));
          tipOn(link, ["In anderer Gruppe", "Öffnet diese Gruppe"], false);
          li.append(link);
        } else {
          const pub = data.pages[page].publications.find(([iri]) => iri === entry);
          li.className = "net-outside";
          li.append(node("span", pub?.[1] || entry), chip("none", ["Ohne Vorschlag"]));
        }
        targets.append(li);
      }
      group.append(targets);
      rightList.append(group);
    }
    for (const [page, prints] of shownNeighbours) {
      const li = node("li", undefined, "net-neighbour");
      const button = node("button");
      button.type = "button";
      button.dataset.key = "n" + page;
      const said = plural(prints.size, UNITS.druckobjekte) + " der gezeigten auch hierher vorgeschlagen";
      button.setAttribute("aria-label", pageTitle(page) + ": " + said + ", aufklappen");
      const more = node("span", undefined, "net-meta");
      more.append(iconSvg("expand"), node("span", count.format(prints.size)));
      button.append(node("span", pageTitle(page)), more);
      tipOn(button, [pageTitle(page), said, "Klick klappt die Seite auf"], false);
      button.onclick = () => go({ expanded: [...view.expanded, page] }, "net-expand");
      rowOf.set("n" + page, row++);
      li.append(button);
      rightList.append(li);
    }
    if (neighbours.size > shownNeighbours.length)
      rightList.append(
        node(
          "li",
          "Weitere " + plural(neighbours.size - shownNeighbours.length, [, "Seite", "Seiten"]) + " über die Seitenwahl",
          "net-rest",
        ),
      );
    rightColumn.append(rightList);

    // Left side ordered by the mean row of its targets, which keeps lines short.
    const lines = [];
    for (const p of shownPrints)
      for (const edge of edgesOf.print.get(p)) {
        const t = edge[1];
        const page = data.targets.page[t];
        if (open.includes(page)) lines.push({ from: "p" + p, to: "t" + t, edge });
        else if (rowOf.has("n" + page)) lines.push({ from: "p" + p, to: "n" + page, aggregate: true });
      }
    const unique = new Map(lines.map((line) => [line.from + ">" + line.to, line]));
    const centre = new Map();
    for (const line of unique.values()) {
      const at = centre.get(line.from) || [0, 0];
      centre.set(line.from, [at[0] + rowOf.get(line.to), at[1] + 1]);
    }
    const leftOrder = [...shownPrints].sort((a, b) => {
      const [sa, na] = centre.get("p" + a) || [0, 1];
      const [sb, nb] = centre.get("p" + b) || [0, 1];
      return sa / na - sb / nb || (data.print.id[a] < data.print.id[b] ? -1 : 1);
    });
    const leftList = node("ul");
    for (const p of leftOrder) {
      const li = node("li");
      const link = printLink(p);
      link.dataset.key = "p" + p;
      li.append(link);
      leftList.append(li);
    }
    leftColumn.append(leftList);
    const middle = node("div", undefined, "net-middle");
    middle.append(svg);
    drawing.append(legend, leftColumn, middle, rightColumn);

    const keyed = (key) => drawing.querySelector(`[data-key="${CSS.escape(key)}"]`);
    relink = () => {
      svg.replaceChildren();
      const frame = svg.getBoundingClientRect();
      for (const line of unique.values()) {
        const from = keyed(line.from)?.getBoundingClientRect();
        const to = keyed(line.to)?.getBoundingClientRect();
        if (!from || !to) continue;
        const y1 = from.top + from.height / 2 - frame.top;
        const y2 = to.top + Math.min(to.height / 2, 14) - frame.top;
        const w = frame.width;
        const path = document.createElementNS(svg.namespaceURI, "path");
        path.setAttribute("d", `M0 ${y1} C${w / 2} ${y1} ${w / 2} ${y2} ${w} ${y2}`);
        path.dataset.from = line.from;
        path.dataset.to = line.to;
        if (line.aggregate) path.classList.add("aggregate");
        svg.append(path);
      }
    };
    relink();

    function focusNode(key) {
      drawing.classList.toggle("focused", Boolean(key));
      for (const path of svg.children) path.classList.toggle("on", path.dataset.from === key || path.dataset.to === key);
      for (const el of drawing.querySelectorAll(".near")) el.classList.remove("near");
      if (!key) {
        $("net-focus").textContent = "";
        return;
      }
      for (const path of svg.querySelectorAll(".on"))
        keyed(path.dataset.from === key ? path.dataset.to : path.dataset.from)?.classList.add("near");
      $("net-focus").textContent = describe(key);
    }
    function describe(key) {
      const kind = key[0];
      const index = Number(key.slice(1));
      if (kind === "p") {
        const parts = edgesOf.print
          .get(index)
          .map(([, t, evidence]) => pageTitle(data.targets.page[t]) + ", " + targetLabel(t) + " (" + fieldText(evidence) + ")");
        return data.print.id[index] + " ist vorgeschlagen für " + parts.join("; ") + ".";
      }
      if (kind === "t") {
        const parts = edgesOf.targets.get(index).map(([p, , evidence]) => data.print.id[p] + " (" + fieldText(evidence) + ")");
        return targetLabel(index) + " hat Vorschläge von " + parts.join("; ") + ".";
      }
      if (kind === "n")
        return (
          pageTitle(index) +
          ": " +
          plural(neighbours.get(index).size, UNITS.druckobjekte) +
          " dieser Ansicht sind auch hierher vorgeschlagen."
        );
      return "";
    }
    highlight = focusNode;

    drawEdges([...unique.values()].filter((line) => line.edge));
  }

  function drawEdges(lines) {
    const table = $("net-edges");
    table.replaceChildren();
    const head = table.createTHead().insertRow();
    for (const label of ["Druckobjekt", "Wiki-Ziel", "Übereinstimmende Felder", "Regel"]) {
      const th = node("th", label);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const { edge } of lines.slice(0, view.edges)) {
      const [p, t, evidence] = edge;
      const row = body.insertRow();
      row.insertCell().textContent = data.print.id[p];
      row.insertCell().textContent = pageTitle(data.targets.page[t]) + ", " + targetLabel(t);
      // The p07 rule requires title and year before it compares a further field.
      const base = evidence.every(([, rule]) => data.rules[rule].includes("title-year"));
      row.insertCell().textContent = (base ? "Titel, Jahr und " : "") + fieldText(evidence);
      row.insertCell().textContent = ruleText(evidence);
    }
    $("net-edges-more").hidden = lines.length <= view.edges;
  }

  function render() {
    drawOverview();
    drawComponent();
  }

  $("net-state").onchange = () => go({ state: pickIndex($("net-state").value || null, STATES.length) }, "net-state");
  $("net-expand").onchange = () => {
    const page = Number($("net-expand").value);
    if (page) go({ expanded: [...view.expanded, page] }, "net-expand");
  };
  $("net-edges-more").onclick = () => {
    view.edges += 50;
    drawComponent();
  };

  $("net-status").hidden = true;
  $("net-body").hidden = false;
  render();
  const box = $("net-figure");
  figure.draw(box.clientWidth, box.clientHeight);
  let lastWidth = $("net-drawing").clientWidth;
  new ResizeObserver(() => {
    const width = $("net-drawing").clientWidth;
    if (width === lastWidth) return;
    lastWidth = width;
    relink();
  }).observe($("net-drawing"));
  let lastFigure = [box.clientWidth, box.clientHeight].join();
  new ResizeObserver(() => {
    const size = [box.clientWidth, box.clientHeight].join();
    if (size === lastFigure) return;
    lastFigure = size;
    figure.draw(box.clientWidth, box.clientHeight);
  }).observe(box);
}
