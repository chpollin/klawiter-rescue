// Shared model of the units in cells.json: one unit per Wiki content page
// and per print object, Wiki pages first. The holdings page and the dashboard
// read the same dimensions, so a criterion means the same on both and a URL
// criterion `k=key:cat` carries over between them.
export const count = new Intl.NumberFormat("de");
export const SOURCES = ["Wiki-Seiten", "Hauptband", "Addendum I", "Addendum II"];
export const KINDS = [
  "Ausgabenseiten",
  "Werkübersichten",
  "Autorenseiten",
  "Sonstige Seiten",
  "Unbestimmte Seitenfunktion",
];
export const SECTIONS = "ABCDEFGHIJKLMNOPQR".split("");
// The compiler's own section names, as the print volumes head them.
export const SECTION_NAMES = {
  A: "Collected Works",
  B: "Selected Works",
  C: "Essays and Lectures in Book Form",
  D: "Poetry",
  E: "Dramas",
  F: "Fiction",
  G: "Historical and Biographical Studies",
  H: "Essays, Lectures and Reviews",
  I: "Translations by Zweig",
  J: "Forewords and Afterwords by Zweig",
  K: "Correspondence",
  L: "Secondary Literature",
  M: "Reviews of Zweig's Works",
  N: "Film Versions of Zweig's Works",
  O: "Zweig's Works Set to Music",
  P: "Zweig Symposia",
  Q: "Works Dedicated to Zweig",
  R: "Handwritten Dedications",
};
export const PERIODS = [
  ["Vor 1920", 1919],
  ["1920–1949", 1949],
  ["1950–1979", 1979],
  ["1980–1999", 1999],
  ["Ab 2000", Infinity],
];
// Colour roles of the dashboard and the deep pages. One hue family carries one
// meaning on a screen, so two meanings shown side by side never share a hue:
//   accent    burgundy (--accent in overview.css): selection, links, focus;
//             no data category uses it
//   loss      vermilion (--loss): a value lost on its way to the TEI export
//   wiki      blues: Wiki page types and the Wiki source
//   print     greens and olives: print types and the three print volumes
//   proposal  violets (--proposal): print match, network classes and the
//             proposal lines; always hatched or dashed, never solid as a decision
//   field     the field states: a rule value dark neutral, an LLM value ochre
//             and hatched, an unrecorded method mid neutral, gaps pale sand
//   count     neutral (--count): bars that only count, as in the Zeit panel
//   gap       pale and hollow: no value, no year, no read type
// The period and text-share ramps colour only bestand.html, one at a time.
// Marks keep 3:1 against the paper ground except gaps, which stay pale on
// purpose and carry an outline where they are drawn. The CSS tokens in
// overview.css repeat the values of `ROLES`.
export const ROLES = {
  accent: "#73334c",
  loss: "#c2401f",
  proposal: "#7b4f9e",
  print: "#3f3532",
  count: "#6f6460",
  rule: "#4f4541",
  llm: "#ab6c28",
  open: "#938880",
  gap: "#ddd3c9",
  ruleGap: "#c4a98f",
  bar: "#877b74",
};
const WIKI_TYPES = {
  "secondary-literature": "Sekundärliteratur",
  fiction: "Erzählende Prosa",
  essay: "Essay",
  "historical-study": "Historische Studie",
  poetry: "Lyrik",
};
const PRINT_TYPES = {
  collection_contribution: "Beitrag in Sammelwerk",
  periodical_contribution: "Beitrag in Periodikum",
  book_edition: "Buchausgabe",
  holding: "Bestandsnachweis",
  reference: "Verweis",
  "": "Ohne gelesenen Typ",
};
// Two separate families: Wiki types in blues, print types in greens, each
// ending in its residual category; "Ohne gelesenen Typ" is a gap.
const WIKI_COLORS = ["#1f4e79", "#3a7ca5", "#2a8a9a", "#5464a8", "#5d93ba", "#74889a"];
const PRINT_COLORS = ["#2f6b3f", "#6c8a2a", "#1d4f3a", "#4f9a72", "#85852f", "#e6e0d8", "#7d8b78"];
export const PROPOSAL_COLORS = ["#9a7bbf", "#8462ad", "#7b4f9e", "#583882", "#3e2560"];
export const FIELD_NAMES = {
  year: "Jahr",
  yearRaw: "Jahr",
  allYears: "Weitere Jahre",
  title: "Titel",
  subtitle: "Untertitel",
  originalTitle: "Originaltitel",
  imprint: "Impressum",
  imprints: "Impressum",
  publisher: "Verlag",
  places: "Ort",
  location: "Ort",
  allLocations: "Weitere Orte",
  extent: "Umfang",
  pageCount: "Umfang",
  editionStatement: "Ausgabebezeichnung",
  edition_notes: "Auflagenvermerk",
  series: "Reihe",
  seriesVolume: "Reihenband",
  credits: "Beteiligte",
  persons: "Beteiligte",
  translator: "Übersetzer",
  contributions: "Beiträge",
  contents: "Inhalt",
  contentItems: "Inhalt",
  language: "Sprache",
  note: "Anmerkung",
  notes: "Anmerkung",
  references: "Verweise",
  hosts: "Trägerwerk",
  periodicals: "Zeitschrift",
  informants: "Gewährsleute",
  holdings: "Bestandsnachweis",
  work_refs: "Werkverweis",
  relation: "Beziehung",
  container: "Trägerwerk",
  online: "Online",
};
export const fieldLabel = (field) => (field === "Seitenzahl" ? "Umfang" : field);

export function node(tag, text, className) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (className) el.className = className;
  return el;
}
export const fold = (text) =>
  text
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/ß/g, "ss");

// A category may carry `mark`, read by the dashboard to draw it weaker than a
// decision or a rule value: "proposed" for a proposal, "llm" for an LLM value,
// "gap" for an empty or deliberately empty field, "none" where a source has no
// such field. The holdings page ignores it.
export function dimensions(data, total, wikiCount) {
  const wiki = data.wiki;
  const print = data.print;
  const fill = (pick) => {
    const values = new Uint8Array(total);
    for (let unit = 0; unit < total; unit++)
      values[unit] = pick(unit < wikiCount, unit < wikiCount ? unit : unit - wikiCount);
    return values;
  };
  const cats = (labels, colors, marks, notes) =>
    labels.map((label, index) => ({
      label,
      color: colors?.[index],
      mark: marks?.[index],
      note: notes?.[index],
    }));
  const period = (year) =>
    year === null ? 5 : PERIODS.findIndex(([, end]) => year <= end);
  const typeLabels = [
    ...Object.values(WIKI_TYPES),
    "Weitere Wiki-Typen",
    ...Object.values(PRINT_TYPES),
    "Weitere Drucktypen",
  ];
  const wikiKeys = Object.keys(WIKI_TYPES);
  const printKeys = Object.keys(PRINT_TYPES);
  const list = [
    {
      key: "quelle",
      label: "Quelle",
      cats: cats(SOURCES, [WIKI_COLORS[0], PRINT_COLORS[2], PRINT_COLORS[1], PRINT_COLORS[3]]),
      values: fill((isWiki, i) => (isWiki ? 0 : 1 + print.volume[i])),
    },
    {
      // A target is one publication of a Wiki page or a whole Wiki page.
      key: "abgleich",
      label: "Druckabgleich",
      cats: cats(
        ["Ohne Vorschlag", "Ein Ziel", "Mehrere Ziele", "Ein und mehrere Ziele"],
        ["#ddd5ce", PROPOSAL_COLORS[1], PROPOSAL_COLORS[3], PROPOSAL_COLORS[2]],
        [undefined, "proposed", "proposed", "proposed"],
        [
          "Kein Druckobjekt ist für die Seite vorgeschlagen, oder das Druckobjekt hat keinen Vorschlag.",
          "Druckobjekt mit genau einem vorgeschlagenen Ziel, oder Wiki-Seite, die nur solche Druckobjekte vorschlagen. Ein Ziel ist eine Publikation oder eine ganze Wiki-Seite.",
          "Druckobjekt mit mehreren vorgeschlagenen Zielen, oder Wiki-Seite, die nur solche Druckobjekte vorschlagen.",
          "Nur Wiki-Seiten: Die Seite schlagen Druckobjekte mit einem Ziel und Druckobjekte mit mehreren Zielen vor.",
        ],
      ),
      values: fill((isWiki, i) =>
        isWiki ? wiki.reach[i] : Math.min(print.targets[i], 2),
      ),
    },
    {
      key: "zeit",
      label: "Zeitraum",
      cats: cats(
        [...PERIODS.map(([label]) => label), "Ohne Jahr"],
        ["#d3e3e0", "#a5c6c1", "#73a39d", "#467d77", "#27544f", "#f2eee8"],
        [, , , , , "gap"],
      ),
      values: fill((isWiki, i) => period((isWiki ? wiki : print).year[i])),
    },
    {
      key: "typ",
      label: "Typ",
      cats: cats(
        typeLabels,
        [...WIKI_COLORS, ...PRINT_COLORS],
        typeLabels.map((label) => (label === PRINT_TYPES[""] ? "gap" : undefined)),
      ),
      values: fill((isWiki, i) => {
        if (isWiki) {
          const at = wikiKeys.indexOf(wiki.type[i]);
          return at < 0 ? wikiKeys.length : at;
        }
        const at = printKeys.indexOf(print.type[i]);
        return wikiKeys.length + 1 + (at < 0 ? printKeys.length : at);
      }),
    },
    ...data.fields.map((field) => ({
      key: "feld-" + field,
      field,
      label: fieldLabel(field),
      cats: cats(
        [
          "Leer",
          "Lücke nach Regel",
          "Regelbasiert",
          "LLM-Ergänzung",
          "Verfahren offen",
          "Im Druck kein Feld",
        ],
        [ROLES.gap, ROLES.ruleGap, ROLES.rule, ROLES.llm, ROLES.open, "#f1ece5"],
        ["gap", "gap", undefined, "llm", undefined, "none"],
      ),
      values: fill((isWiki, i) => (isWiki ? wiki : print).fields[field][i]),
    })),
    {
      key: "text",
      label: "Text ohne gelesenen Wert",
      cats: cats(
        ["0–19 %", "20–39 %", "40–59 %", "60–79 %", "80–100 %", "Ohne Text"],
        ["#eadfe3", "#d3b9c3", "#b68b9c", "#955f75", "#6c3a50", "#cfc9c3"],
      ),
      values: fill((isWiki, i) => {
        const share = (isWiki ? wiki : print).unread[i];
        return share < 0 ? 5 : Math.min(4, Math.floor(share / 20));
      }),
    },
    {
      key: "gliederung",
      label: "Gliederung",
      cats: cats([
        ...KINDS,
        ...SECTIONS.map((letter) => letter + " " + SECTION_NAMES[letter]),
      ]),
      values: fill((isWiki, i) =>
        isWiki ? wiki.kind[i] : KINDS.length + SECTIONS.indexOf(print.part[i]),
      ),
    },
  ];
  return new Map(list.map((dim) => [dim.key, dim]));
}

// Index arithmetic and labels of one unit. A unit is an index into all units,
// Wiki pages first; `local` is its index inside its own source arrays.
export function unitHelpers(data, dims) {
  const wikiCount = data.wiki.id.length;
  const total = wikiCount + data.print.id.length;
  const source = dims.get("quelle").values;
  const place = dims.get("gliederung");
  const isWiki = (unit) => unit < wikiCount;
  const local = (unit) => (isWiki(unit) ? unit : unit - wikiCount);
  const printIndex = new Map(data.print.id.map((id, i) => [id, i]));
  const wikiIndex = new Map(data.wiki.id.map((id, i) => [id, i]));
  function title(unit) {
    const i = local(unit);
    if (isWiki(unit)) return data.wiki.title[i];
    return (
      [data.print.address[i], data.print.title[i]].filter(Boolean).join(", ") ||
      "Druckobjekt ohne gelesenen Titel"
    );
  }
  const unitPlace = (unit) => place.cats[place.values[unit]].label;
  const year = (unit) => (isWiki(unit) ? data.wiki : data.print).year[local(unit)];
  const meta = (unit) =>
    isWiki(unit)
      ? "Wiki-Seite " + data.wiki.id[unit] + ", " + unitPlace(unit)
      : SOURCES[source[unit]] + ", " + unitPlace(unit);
  // The URL form of a unit, shared with the holdings page: w<page id> or p<print id>.
  const key = (unit) =>
    isWiki(unit) ? "w" + data.wiki.id[unit] : "p" + data.print.id[local(unit)];
  function fromKey(text) {
    if (!text) return undefined;
    const index =
      text[0] === "w"
        ? wikiIndex.get(Number(text.slice(1)))
        : text[0] === "p"
          ? printIndex.get(text.slice(1))
          : undefined;
    if (index === undefined) return undefined;
    return text[0] === "w" ? index : wikiCount + index;
  }
  return {
    total,
    wikiCount,
    source,
    isWiki,
    local,
    title,
    meta,
    place: unitPlace,
    year,
    key,
    fromKey,
    printIndex,
    wikiIndex,
  };
}
