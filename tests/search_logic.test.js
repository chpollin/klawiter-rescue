/**
 * Pins the search behaviour of the results view.
 *
 * Diacritics: the corpus is full of transliterations, so an index without
 * folding answers "Zoscenko" with nothing while "Zoščenko" is right
 * there, and one that folds consonants as well answers "Rilke" with "Relgis".
 * Highlighting: marking has to run on the raw title and escaping on the
 * segments, or a query with an apostrophe never matches and a query like "amp"
 * cuts an entity in half. Facet counting: a facet counts against the other
 * filters, never against its own, or its alternatives vanish on selection.
 */
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const DOCS = path.join(__dirname, '..', 'docs');

function loadUtils(name) {
  const ctx = { console };
  vm.createContext(ctx);
  for (const file of ['constants.js', 'utils.js']) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, 'js', file), 'utf8'), ctx);
  }
  return vm.runInContext(name, ctx);
}

function loadApp() {
  const location = { hash: '', pathname: '/', hostname: 'localhost' };
  const ctx = {
    window: { location, addEventListener() {} },
    document: { addEventListener() {}, getElementById() { return null; } },
    location,
    history: { replaceState() {}, pushState() {} },
    URLSearchParams,
    console,
  };
  vm.createContext(ctx);
  // Plain scripts sharing one global scope: app.js reads the label tables of
  // constants.js and the helpers of utils.js.
  for (const file of ['constants.js', 'utils.js']) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, 'js', file), 'utf8'), ctx);
  }
  const source = fs.readFileSync(path.join(DOCS, 'js', 'app.js'), 'utf8');
  return vm.runInContext(source + '\nApp', ctx);
}

/** App with the published holding and its index. */
function loadHolding() {
  const App = loadApp();
  App.entries = JSON.parse(fs.readFileSync(path.join(DOCS, 'data', 'klawiter.json'), 'utf8')).entries;
  App.buildIndex();
  return App;
}

/** App plus the facet sidebar, which counts through App's axis values. */
function loadFacets() {
  const location = { hash: '', pathname: '/', hostname: 'localhost' };
  const ctx = {
    window: { location, addEventListener() {} },
    document: { addEventListener() {}, getElementById() { return null; } },
    location,
    history: { replaceState() {}, pushState() {} },
    URLSearchParams,
    console,
  };
  vm.createContext(ctx);
  for (const file of ['constants.js', 'utils.js', 'app.js', 'facets.js']) {
    vm.runInContext(fs.readFileSync(path.join(DOCS, 'js', file), 'utf8'), ctx);
  }
  return vm.runInContext('({ App, Facets })', ctx);
}

// Two real pages of the holding whose publications disagree with the flat
// fields: page 1800 has a 1947 and a 1960 edition, page 4445 a German book of
// 2000 and an Arabic article of 2015 published in Rabat.
const PUBLICATION_PAGES = [
  { sourcePageId: 1800, entryType: 'historical-study',
    title: 'Romanŭt na edin zhivot. Balzak',
    year: 1947, language: 'Bulgarian', location: 'Sofija', timePeriod: 'post-wwii',
    pageKind: 'edition-page', publicationCount: 2,
    publicationYears: [1947, 1960], publicationLanguages: ['Bulgarian'],
    publicationPlaces: ['Sofija'] },
  { sourcePageId: 4445, entryType: 'secondary-literature',
    title: 'Al-Bāḥ, Muḥammad / El-bah, Mohammed',
    year: 2000, language: 'Arabic', location: 'Freiburg', timePeriod: 'late-20c',
    pageKind: 'author-page', publicationCount: 2,
    publicationYears: [2000, 2015], publicationLanguages: ['German', 'Arabic'],
    publicationPlaces: ['Freiburg im Breisgau', 'Rabat'] },
];

test('a page belongs to every year, language and place of its publications', () => {
  const { App, Facets } = loadFacets();
  const keep = (entry, filters) => App._matchesFilters(entry, filters, App.yearBounds(filters));
  const [editionPage, authorPage] = PUBLICATION_PAGES;

  // The 1960 edition of page 1800 is a publication of that page; the flat year
  // names its first edition alone, so the page used to be missing here.
  assert.strictEqual(keep(editionPage, { years: '1960-1960' }), true);
  assert.strictEqual(keep(authorPage, { years: '1960-1960' }), false);
  // A page carrying a German and an Arabic publication is under both.
  assert.strictEqual(keep(authorPage, { language: 'German' }), true);
  assert.strictEqual(keep(authorPage, { language: 'Arabic' }), true);
  assert.strictEqual(keep(editionPage, { language: 'German' }), false);
  // The place of the article's container is a place of the page.
  assert.strictEqual(keep(authorPage, { location: 'Rabat' }), true);
  assert.strictEqual(keep(authorPage, { location: 'Freiburg' }), false);
  // Two publication years, two periods.
  assert.strictEqual(keep(authorPage, { period: 'late-20c' }), true);
  assert.strictEqual(keep(authorPage, { period: 'contemporary' }), true);
  assert.strictEqual(keep(editionPage, { period: 'post-wwii' }), true);
  // A range spanning neither year is not met by one year above and one below.
  assert.strictEqual(keep(authorPage, { years: '2005-2010' }), false);

  // The facet counts what the filter selects, value by value.
  for (const [filterKey, field] of [['language', 'language'], ['location', 'location'],
    ['period', 'timePeriod']]) {
    const counts = Facets._counts(PUBLICATION_PAGES, field, filterKey);
    for (const [value, count] of Object.entries(counts)) {
      assert.strictEqual(
        App._applyFilterSet(PUBLICATION_PAGES, { [filterKey]: value }).length, count,
        `${filterKey}=${value}`);
    }
  }
  const languages = Facets._counts(PUBLICATION_PAGES, 'language', 'language');
  assert.strictEqual(languages.German, 1);
  assert.strictEqual(languages.Arabic, 1);
  assert.strictEqual(languages.Bulgarian, 1);
  const places = Facets._counts(PUBLICATION_PAGES, 'location', 'location');
  assert.strictEqual(places.Rabat, 1);
  assert.strictEqual(places['Freiburg im Breisgau'], 1);
  assert.strictEqual(places.Freiburg, undefined, 'the flat place gives way to the layer');
});

const SAMPLE = [
  { sourcePageId: 1, title: 'Zoščenko, Mixail', entryType: 'fiction', language: 'Russian' },
  { sourcePageId: 2, title: "L'amour de la vie", entryType: 'fiction', language: 'French' },
  { sourcePageId: 3, title: 'Marie Antoinette', entryType: 'essay', language: 'German' },
  { sourcePageId: 4, title: 'Sternstunden', entryType: 'essay', language: 'French' },
];

test('the index folds diacritics, so a plain spelling finds the transliteration', () => {
  const App = loadApp();
  App.entries = SAMPLE;
  App.buildIndex();
  assert.strictEqual(JSON.stringify(App.search('Zoscenko')), '[0]');
  // The exact spelling keeps working, and an unrelated word still misses.
  assert.strictEqual(JSON.stringify(App.search('Zoščenko')), '[0]');
  assert.strictEqual(JSON.stringify(App.search('Hamburg')), '[]');
});

test('the index folds diacritics alone, so no hit misses the word searched for', () => {
  // Titles of the holding: folding consonants as well would read "Rilke"
  // as "Relgis" and "Zettl" as "Zeitlose".
  const App = loadApp();
  App.entries = [
    { sourcePageId: 2219, title: 'Relgis, Eugen' },
    { sourcePageId: 2826, title: 'Rilke, Rainer Maria / Essays' },
    { sourcePageId: 4721, title: 'Zeitlose' },
    { sourcePageId: 2282, title: 'Müller, Karl' },
  ];
  App.buildIndex();
  const hits = q => JSON.stringify(App.search(q));
  assert.strictEqual(hits('Rilke'), '[1]');
  assert.strictEqual(hits('Zettl'), '[]');
  assert.strictEqual(hits('muller'), '[3]');
  assert.strictEqual(hits('müll'), '[3]');
});

// One word of the holding per letter, with every way to type it. The first
// column is the spelling of the source.
const SPELLED = [
  ['Fränkel', 'Fraenkel', 'Frankel'], ['Löffler', 'Loeffler', 'Loffler'],
  ['Müller', 'Mueller', 'Muller'], ['Nachlaß', 'Nachlass'], ['Œuvres', 'Oeuvres'],
  ['Kjærgaard', 'Kjaergaard'], ['København', 'Koebenhavn', 'Kobenhavn'],
  ['Månsson', 'Maansson', 'Mansson'], ['Światłowska', 'Swiatlowska'],
  ['Đorđević', 'Dordevic'], ['Sabırsız', 'Sabirsiz'], ['Hvězdné', 'Hvezdne'],
];

test('every spelling of a letter finds every other, in the source and in the query', () => {
  for (const spellings of SPELLED) {
    const App = loadApp();
    App.entries = [...spellings, spellings[0].normalize('NFD')].map(title => ({ title }));
    const all = JSON.stringify(App.entries.map((_, i) => i));
    App.buildIndex();
    for (const q of [...spellings, spellings[0].normalize('NFD'), spellings[0].toUpperCase()]) {
      assert.strictEqual(JSON.stringify(App.search(q)), all, `${q} in ${spellings}`);
    }
  }
});

test('the spelling of a query changes neither its hits nor their order', () => {
  const App = loadHolding();
  const ids = q => Array.from(App.search(q), i => App.entries[i].sourcePageId);
  for (const [first, ...others] of [...SPELLED,
    ['Weiß, Ernst', 'Weiss, Ernst'], ['das ß', 'das ss'], ['Strauß', 'Strauss'], ['cœur', 'coeur'],
    ['Verwirrung der Gefühle', 'Verwirrung der Gefuehle', 'Verwirrung der Gefuhle'],
    ['Zweig München', 'Zweig Muenchen', 'Zweig Munchen'],
  ]) {
    assert.ok(ids(first).length, first);
    for (const q of others) assert.deepStrictEqual(ids(q), ids(first), q);
  }
  // The word in the title ranks before the one in the text of page 331.
  assert.strictEqual(ids('Mueller')[0], 2282);
  assert.ok(ids('Mueller').includes(331));
  assert.strictEqual(ids('Verwirrung der Gefuehle')[0], 285);
});

test('the page of a searched name comes first, else its sub-pages, and works keep their rank', () => {
  const App = loadHolding();
  const ids = q => Array.from(App.search(q), i => App.entries[i].sourcePageId);
  assert.strictEqual(ids('Fischer, Johannes')[0], 5973);
  assert.strictEqual(ids('fischer johannes')[0], 5973, 'punctuation and case do not count');
  assert.strictEqual(ids('Mueller, Karl')[0], 2282);
  // Neither name has a page of its own.
  assert.deepStrictEqual(ids('Rilke, Rainer Maria').slice(0, 3), [2826, 4399, 5704]);
  assert.deepStrictEqual(ids('Kleist, Heinrich von').slice(0, 2), [5599, 6836]);
  // Works stay where their rank puts them, here the German edition before the translations.
  assert.strictEqual(ids('Amok')[0], 3);
  assert.strictEqual(ids('Verwirrung der Gefühle')[0], 285);
  assert.deepStrictEqual(ids('a'.repeat(50000)), [], 'an endless word finds nothing');
});

test('each title word finds the words that begin with it and nothing else', () => {
  // The reference spells every word out in all its ways and looks up the
  // beginning of each. It shares no code with the search. Words with "å" stay
  // out, because whole spellings cannot tell "å" and "ä" apart in a plain "a".
  const WAYS = { ß: ['ss'], æ: ['ae'], œ: ['oe'], ł: ['l'], đ: ['d'], ı: ['i'],
    ä: ['ä', 'ae', 'a'], ö: ['ö', 'oe', 'o'], ø: ['ö', 'oe', 'o'], ü: ['ü', 'ue', 'u'], å: ['å', 'aa', 'a'] };
  const ways = word => [...word.normalize('NFC')].reduce((heads, c) => {
    const tails = WAYS[c] || [c.normalize('NFD').replace(/\p{M}/gu, '')];
    return heads.flatMap(head => tails.map(tail => head + tail));
  }, ['']);
  const tokens = text => text.toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || [];
  const marks = /['`´ʹʻʼʽʾʿˈ‘’‛′]/g;

  const App = loadHolding();
  const forms = new Map();
  const umlauts = new Map();
  const add = (map, key, value) => map.set(key, (map.get(key) || new Set()).add(value));
  App.entries.forEach((e, i) => {
    const text = [e.title, e.originalTitle, e.fullBibliographicEntry, e.publisher, e.location,
      e.language, e.translator, ...(e.categories || [])].filter(Boolean).join(' ');
    for (const word of new Set([...tokens(text), ...tokens(text.replace(marks, ''))])) {
      const spelled = ways(word);
      for (const form of spelled) add(forms, form, i);
      if (spelled.length > 1 && word.normalize('NFC').length > 2) {
        for (const form of spelled) add(umlauts, form, word);
      }
    }
  });
  const sorted = [...forms.keys()].sort();
  const reference = word => {
    const found = new Set();
    for (const same of [word, ...(umlauts.get(ways(word)[0]) || [])]) {
      for (const start of ways(same)) {
        let low = 0;
        for (let high = sorted.length; low < high;) {
          const mid = (low + high) >> 1;
          if (sorted[mid] < start) low = mid + 1; else high = mid;
        }
        for (; low < sorted.length && sorted[low].startsWith(start); low++) {
          for (const i of forms.get(sorted[low])) found.add(i);
        }
      }
    }
    return found;
  };
  const check = (query, words) => {
    const [first, ...others] = words.map(reference);
    const expected = [...first].filter(i => others.every(found => found.has(i)));
    const got = Array.from(App.search(query)).sort((a, b) => a - b);
    if (JSON.stringify(got) !== JSON.stringify(expected.sort((a, b) => a - b).slice(0, App.SEARCH_LIMIT))) {
      wrong.push(`${query}: ${got.length} hits, ${expected.length} expected`);
    }
  };
  const wrong = [];
  const titles = App.entries.map(e => (e.title || '').normalize('NFC').replace(marks, ''))
    .filter(title => !/å/i.test(title));
  for (const word of new Set(titles.flatMap(tokens))) check(word, [word]);
  titles.filter((_, i) => i % 10 === 0).forEach(title => check(title, tokens(title)));
  assert.deepStrictEqual(wrong, []);
});

test('a written-out vowel is no umlaut where no umlaut word stands', () => {
  const App = loadApp();
  App.entries = [
    { sourcePageId: 5782, title: 'El ritmo de Nueva York' },
    { sourcePageId: 2282, title: 'Müller, Karl' },
    { sourcePageId: 1670, title: 'Neue Freie Presse' },
    { sourcePageId: 2219, title: 'Relgis, Eugen' },
  ];
  App.buildIndex();
  const hits = q => JSON.stringify(App.search(q));
  assert.strictEqual(hits('neue'), '[2]');
  assert.strictEqual(hits('nueva'), '[0]');
  assert.strictEqual(hits('nuva'), '[]');
  assert.strictEqual(hits('Mueller Karl'), '[1]');
  assert.strictEqual(hits('Mueller Eugen'), '[]');
});

test('the batch export button says that it takes every publication of the entries', () => {
  const App = loadApp();
  App.filtered = Array.from({ length: 1171 }, () => ({}));
  assert.strictEqual(App._batchExportLabel(), 'Export all publications of 1,171 entries as BibTeX');
  App.filtered = [{}];
  assert.strictEqual(App._batchExportLabel(), 'Export all publications of 1 entry as BibTeX');
});

test('transliteration marks and apostrophes fold away in index and query', () => {
  // Page 4445: "Ṣūrat al-marʾah" with the modifier letters ʾ and ʿ.
  const App = loadApp();
  App.entries = [
    { sourcePageId: 4445, title: "Ṣūrat al-marʾah waʾl-rajul fī uqṣūṣat 'Arbaʿ wa-ʿishrūn'" },
    { sourcePageId: 9, title: "O'Brien, Kate" },
  ];
  App.buildIndex();
  const hits = q => JSON.stringify(App.search(q));
  assert.strictEqual(hits('marah'), '[0]');
  assert.strictEqual(hits('marʾah'), '[0]');
  assert.strictEqual(hits('ishrun'), '[0]');
  // The word with its mark stays indexed, so its parts still find it.
  assert.strictEqual(hits('Brien'), '[1]');
  assert.strictEqual(hits("O'Brien"), '[1]');
  assert.strictEqual(hits('obrien'), '[1]');
});

test('highlighting marks the raw text and escapes the segments', () => {
  const hlEsc = loadUtils('hlEsc');

  // An apostrophe in the query used to be compared against &#39; and never hit.
  assert.strictEqual(hlEsc("L'amour", "l'amour"), "<mark>L&#39;amour</mark>");

  // "amp" must not find the escaping of "&" and tear the entity apart.
  assert.strictEqual(hlEsc('Fischer & Co.', 'amp'), 'Fischer &amp; Co.');
  assert.strictEqual(hlEsc('Fischer & Co.', 'fischer'), '<mark>Fischer</mark> &amp; Co.');

  // Angle brackets stay escaped inside and outside a mark.
  assert.strictEqual(hlEsc('<b>Zweig</b>', 'zweig'),
    '&lt;b&gt;<mark>Zweig</mark>&lt;/b&gt;');

  // No query, single-letter words and empty text: escape only.
  assert.strictEqual(hlEsc('Fischer & Co.', ''), 'Fischer &amp; Co.');
  assert.strictEqual(hlEsc('Fischer & Co.', 'a'), 'Fischer &amp; Co.');
  assert.strictEqual(hlEsc(null, 'zweig'), '');
});

test('a query below the minimum length runs no search', () => {
  const App = loadApp();
  App.entries = SAMPLE;
  App.state.query = 'z';
  assert.strictEqual(App._queryBase().length, SAMPLE.length);
  assert.strictEqual(App.index, null, 'no index built for a one-character query');

  App.state.query = 'zweig';
  App._queryBase();
  assert.ok(App.index, 'a real query builds the index');
});

test('a facet counts against the other filters, not against its own', () => {
  const App = loadApp();
  App.entries = SAMPLE;
  App.state.query = '';
  App.state.filters = { type: 'fiction' };
  App._filterBase = SAMPLE;

  // Type: counted without the type filter, so both types stay selectable.
  const types = new Set(App.facetCandidates('type').map(e => e.entryType));
  assert.strictEqual(types.size, 2);

  // Language: counted with the type filter applied, so it drills down.
  const langs = App.facetCandidates('language').map(e => e.language).sort();
  assert.strictEqual(JSON.stringify(langs), JSON.stringify(['French', 'Russian']));
});

test('the result label resolves the same labels the chips do', () => {
  const App = loadApp();
  App.state.query = '';
  App.state.filters = { type: 'fiction', period: 'lifetime', category: 'Fiction / Volumes' };
  App._searchCapped = false;

  // The label is the heading of the view: the count first, then what was
  // asked for. A filtered set counts entries, a query counts results.
  const label = App._resultsLabel(3);
  assert.ok(label.startsWith('3 entries: '), label);
  assert.ok(label.includes('Fiction'), label);
  // The period used to reach the label as its raw key while the chip showed
  // the readable name.
  assert.ok(label.includes('Lifetime (1881–1942)'), label);
  // The category was missing from the label entirely.
  assert.ok(label.includes('Fiction / Volumes'), label);

  App.state.query = 'schachnovelle';
  assert.strictEqual(App._resultsLabel(411),
    '411 results for “schachnovelle”: Fiction, Lifetime (1881–1942), Fiction / Volumes');

  // Without query and filters the view is the whole catalogue, not a selection.
  App.state.query = '';
  App.state.filters = {};
  assert.strictEqual(App._resultsLabel(4751), 'All 4,751 entries');
  assert.strictEqual(App._resultsLabel(1), 'All 1 entry');

  // A capped search says so instead of reading as a complete count.
  App.state.query = 'zweig';
  App._searchCapped = true;
  assert.ok(App._resultsLabel(5000).includes('first 5,000 matches'));
});

test('the review facet reads the review state of an entry, absence included', () => {
  const App = loadApp();
  const verified = { review: { status: 'proposed' } };
  const contested = { review: { status: 'contested' } };
  const undecided = {};
  const flagged = { review: { status: 'proposed' }, reviewFlags: [{ code: 'encoding-repaired' }] };

  // The arrays come out of the script context, so they are compared as text.
  assert.strictEqual(JSON.stringify(App.reviewValues(verified)), '["proposed"]');
  assert.strictEqual(JSON.stringify(App.reviewValues(undecided)), '["unreviewed"]');
  // An open flag is an axis of its own, so a flagged entry counts twice.
  assert.strictEqual(JSON.stringify(App.reviewValues(flagged)),
    '["proposed","open-flags"]');
  // A flag raised on a publication of the page counts as well.
  assert.strictEqual(JSON.stringify(App.reviewValues({
    publicationReviewFlags: ['missing-location'] })), '["unreviewed","open-flags"]');

  assert.strictEqual(App.reviewLabel('proposed'), 'Proposed');
  assert.strictEqual(App.reviewLabel('unreviewed'), 'Unreviewed');
  assert.strictEqual(App.reviewLabel('open-flags'), 'Open review flags');

  const kept = (entry, value) => App._matchesFilters(entry, { review: value }, null);
  assert.strictEqual(kept(undecided, 'unreviewed'), true);
  assert.strictEqual(kept(verified, 'unreviewed'), false);
  assert.strictEqual(kept(contested, 'contested'), true);
  assert.strictEqual(kept(flagged, 'open-flags'), true);
  assert.strictEqual(kept(verified, 'open-flags'), false);

  // The facet is addressable, so a hash reproduces the selection.
  assert.strictEqual(
    JSON.stringify(App.filtersFromParams(new URLSearchParams('review=unreviewed'))),
    '{"review":"unreviewed"}');
});

test('the clear-all chip appears only from the second active filter on', () => {
  const App = loadApp();
  App.state.query = '';
  App.state.filters = { type: 'fiction' };
  assert.strictEqual(App._activeFilters().length, 1);

  App.state.query = 'zweig';
  assert.strictEqual(App._activeFilters().length, 2);

  // A decade supersedes a stale range, matching yearBounds, so the two never
  // show up as two separate filters.
  App.state.query = '';
  App.state.filters = { decade: '1930', years: '1900-1910' };
  assert.strictEqual(JSON.stringify(App._activeFilters().map(f => f.key)), '["decade"]');
});

test('an empty list for a non-Latin query says that titles are romanised', () => {
  const App = loadApp();
  App.state.filters = {};
  App.state.query = 'Шахматная';
  const html = App._emptyStateHtml();
  assert.match(html, /No results for “Шахматная”/);
  assert.match(html, /romanised form/);
  assert.match(html, /Shakhmatnaia novella/);
  assert.match(html, /full text of every entry/);

  // A Latin query with diacritics finds nothing for other reasons.
  App.state.query = 'Zoščenkoxyz';
  assert.doesNotMatch(App._emptyStateHtml(), /romanised/);
});
