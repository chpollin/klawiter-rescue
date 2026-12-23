/**
 * Klawiter Bibliography — Main Application
 * 5-view routing: home, results, detail, stats, page (static content)
 */
const App = {
  data: null,
  entries: [],    // the records: namespace 0 and the category pages admitsRecord lets in
  entryMap: new Map(),  // sourcePageId → entry for O(1) lookup
  index: null,
  filtered: [],
  state: {
    query: '',
    filters: {},
    sort: 'relevance',
    records: false,   // the Records route, also without query or filters
    singleEntry: false,  // #entry= permalink: exactly one entry, read as a record
    customLabel: null,  // session list opened from the workbench or Explore
    view: 'home',
    entryId: null,
    page: 0,
    pageSize: 50,
    selectedId: null,  // the result whose card stands in the reading pane
    editMode: false,
    isLocal: window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1',
    pendingEdits: {},  // pageId -> { field: { value, oldValue, provenance } }
  },

  async start() {
    this._bindHelp();
    // A permalink needs records immediately. Local work also needs the edit
    // journal and the print probe, so only the public landing page defers them.
    if (!this.state.isLocal && !location.hash) {
      try {
        const response = await fetch('data/overview.json');
        if (response.ok && !location.hash) {
          const overview = await response.json();
          if (!location.hash && overview.types && overview.coverage &&
              Number.isInteger(overview.pages) && Number.isInteger(overview.values)) {
            this.showView('home');
            Home.render([], overview);
            this._clearUnavailable();
            document.getElementById('loading-indicator').classList.add('hidden');
            this._overview = true;
            this._bindNavigation();
            return;
          }
        }
      } catch {
        // An older deployment can still render the home page from the full file.
      }
    }
    return this.init();
  },

  _bindNavigation() {
    if (this._eventsBound) return;
    this.bindEvents();
    window.addEventListener('hashchange', () => this.handleRoute());
    window.addEventListener('popstate', () => this.handleRoute());
    this._eventsBound = true;
  },

  async init(searching = false) {
    const loading = document.getElementById('loading-indicator');
    if (!searching) {
      document.getElementById('view-home').classList.add('hidden');
      loading.classList.remove('hidden');
    }
    if (this._loadingRecords) return;
    this._loadingRecords = true;
    try {
      const resp = await fetch('data/klawiter.json');
      if (!resp.ok) throw new Error(`data/klawiter.json: HTTP ${resp.status}`);
      this.data = await resp.json();
      this.entries = this.data.entries.filter(e => this.admitsRecord(e));
      this.entryMap = new Map(this.entries.map(e => [e.sourcePageId, e]));
      // Wiki links name main-namespace pages; a category page of the same
      // title must not capture them.
      this.titleMap = new Map(this.entries.filter(e => e.title && e.pageNamespace === 0)
        .map(e => [e.title, e.sourcePageId]));
      loading.classList.add('hidden');
      this._clearUnavailable();
      // The verification runs some fifteen full passes over the corpus and
      // writes to the console; that is a development instrument and has no
      // business in the critical path of the published site.
      if (this.state.isLocal) this.verifyData();
      this._bindNavigation();
      if (this.state.isLocal) {
        Edit.restore();   // recover pending edits from a prior session
        this._notePendingFromPreviousSession();
      }
      this._overview = false;
      this._lastHash = null;
      if (searching && !location.hash) {
        clearTimeout(this._searchTimer);
        const field = document.getElementById('home-search-input');
        document.getElementById('search-status').classList.add('hidden');
        if (field.value.trim().length >= this.MIN_QUERY_LENGTH) this.commitSearch(field.value);
        else this.showView('home');
      } else {
        this.handleRoute();
      }
      this._prewarmIndex();
      this._watchPrint();
    } catch (err) {
      loading.classList.add('hidden');
      const query = searching ? document.getElementById('home-search-input')?.value.trim() : '';
      this._renderUnavailable(err.message, query);
    } finally {
      this._loadingRecords = false;
    }
  },

  /** MediaWiki namespace of category pages. */
  CATEGORY_NAMESPACE: 14,

  /** Fields the rules extract from a page's bibliographic text. */
  BIBLIOGRAPHIC_FIELDS: ['year', 'location', 'publisher', 'translator', 'language', 'pageCount'],

  /**
   * Whether a page is a record of the bibliography. Every main-namespace page
   * is. A category page is one when text remains after its category links
   * and templates and the rules read a bibliographic value from that text,
   * which separates the category pages that carry entries from those that
   * only head a category (their text is empty or their own title) and from
   * the infrastructure pages of the wiki.
   */
  admitsRecord(e) {
    if (!e) return false;
    if (e.pageNamespace === 0) return true;
    if (e.pageNamespace !== this.CATEGORY_NAMESPACE) return false;
    if (!String(e.fullBibliographicEntry || '').trim()) return false;
    return this.BIBLIOGRAPHIC_FIELDS.some(key => e[key] != null && e[key] !== '');
  },

  /** Words for a type, including the category pages the type labels lack. */
  EXTRA_TYPE_LABELS: { category: 'Category page' },

  typeLabel(type) {
    return ENTRY_TYPE_LABELS[type] || this.EXTRA_TYPE_LABELS[type] || type;
  },

  /**
   * Ask once whether print records can join Records here. Where they can, an
   * open list gains its source control, and an address that asked for print
   * before the answer came is routed again.
   */
  _watchPrint() {
    if (!this.state.isLocal || typeof Records === 'undefined') return;
    Records.probePrint().then((ok) => {
      if (!ok || this.state.view !== 'results') return;
      // A permalink card drawn before the answer gains its print links.
      if (this.state.singleEntry) {
        this._lastHash = null;
        this.handleRoute();
        return;
      }
      if (Records.requested && Records.requested !== 'wiki') {
        this._lastHash = null;
        this.handleRoute();
      } else {
        Records.renderSourceControl();
      }
    });
  },

  /**
   * Full-page failure state. Without the dataset nothing in the header does
   * anything, so navigation and search are visibly disabled rather than left
   * inert, and the cause is named next to a retry.
   */
  _renderUnavailable(cause, query = '') {
    document.body.classList.add('app-unavailable');
    for (const id of ['view-results', 'view-stats', 'view-page']) {
      const el = document.getElementById(id);
      if (el) el.classList.add('hidden');
    }
    const input = document.getElementById('search-input');
    if (input) input.disabled = true;
    document.querySelector('.site-nav').inert = true;
    const home = document.getElementById('view-home');
    if (!home) return;
    home.classList.remove('hidden');
    home.innerHTML = `<div class="fatal-error" role="alert">
      <h1>The bibliography could not be loaded.</h1>
      <p class="fatal-cause"></p>
      <p><button id="fatal-retry" class="browse-btn">Retry</button></p>
    </div>`;
    home.querySelector('.fatal-cause').textContent = cause;
    const retry = document.getElementById('fatal-retry');
    if (retry) retry.addEventListener('click', () => {
      // The error panel replaced the input. Retry the last search via its permalink.
      if (!location.hash && query.length >= this.MIN_QUERY_LENGTH) {
        location.hash = this._recordsHash(new URLSearchParams({ q: query }));
      } else {
        this.init();
      }
    });
  },

  _clearUnavailable() {
    document.body.classList.remove('app-unavailable');
    const input = document.getElementById('search-input');
    if (input) input.disabled = false;
    document.querySelector('.site-nav').inert = false;
  },

  /**
   * A restored session shows the save counter while every field stays
   * read-only until edit mode is on. Say so at the badge instead of leaving a
   * counter that answers to nothing.
   */
  _notePendingFromPreviousSession() {
    if (this.state.editMode || Edit.getPendingCount() === 0) return;
    const saveBtn = document.getElementById('edit-save-btn');
    if (!saveBtn || document.getElementById('edit-pending-note')) return;
    const note = document.createElement('span');
    note.id = 'edit-pending-note';
    note.className = 'edit-pending-note';
    note.textContent = 'pending decisions from a previous session — enable Edit to continue';
    saveBtn.insertAdjacentElement('afterend', note);
  },

  verifyData() {
    // The pipeline baseline describes the main namespace; the category pages
    // Records admits as well are counted apart.
    const e = this.entries.filter(x => x.pageNamespace === 0);
    const meta = this.data._meta;
    const warnings = [];

    // Compute actual counts
    const ns0 = e.length;
    const nonNs0 = this.data.entries.length - ns0;
    const redirects = Object.keys(this.data.redirects || {}).length;

    // Field coverage (actual)
    const fields = ['title', 'year', 'publisher', 'location', 'language', 'translator', 'pageCount'];
    const cov = {};
    fields.forEach(f => {
      const count = e.filter(x => x[f] != null && x[f] !== '').length;
      cov[f] = { count, pct: +(100 * count / ns0).toFixed(1) };
    });

    // Diversity
    const langs = new Set(e.map(x => x.language).filter(Boolean));
    const locs = new Set(e.map(x => x.location).filter(Boolean));
    const years = e.map(x => x.year).filter(Boolean);
    const minYear = years.length ? Math.min(...years) : '?';
    const maxYear = years.length ? Math.max(...years) : '?';

    // Types
    const types = {};
    e.forEach(x => { types[x.entryType] = (types[x.entryType] || 0) + 1; });
    const typeCount = Object.keys(types).length;

    // Provenance
    const provCount = e.filter(x => x._provenance).length;

    // Compare against pipeline _meta (if present)
    if (meta) {
      if (meta.ns0Count !== ns0) warnings.push(`ns0 count: expected ${meta.ns0Count}, got ${ns0}`);
      if (meta.redirectCount !== redirects) warnings.push(`redirects: expected ${meta.redirectCount}, got ${redirects}`);
      for (const f of fields) {
        if (meta.fieldCoverage && meta.fieldCoverage[f]) {
          const diff = Math.abs(cov[f].pct - meta.fieldCoverage[f].pct);
          if (diff > 0.1) warnings.push(`${f} coverage: expected ${meta.fieldCoverage[f].pct}%, got ${cov[f].pct}%`);
        }
      }
    }

    // Data quality checks
    const markupTitles = e.filter(x => x.title && (/'''/.test(x.title) || /\[\[|\]\]/.test(x.title)));
    if (markupTitles.length) warnings.push(`${markupTitles.length} titles with wiki markup residue`);
    const noTitle = e.filter(x => !x.title).length;
    if (noTitle) warnings.push(`${noTitle} entries without title`);

    // Compact output
    const covLine = fields.map(f => `${f} ${cov[f].pct}%`).join(' | ');

    console.groupCollapsed(`Klawiter Data Verification — ${ns0} entries (ns0)`);
    console.log(`${ns0} entries (ns0) | ${nonNs0} non-ns0 | ${redirects} redirects`);
    console.log(covLine);
    console.log(`${typeCount} types | ${langs.size} languages | ${locs.size} locations | ${minYear}–${maxYear}`);
    if (provCount) console.log(`Provenance: ${provCount} entries with _provenance data`);
    if (warnings.length === 0) {
      console.log(meta ? 'OK — all counts match pipeline baseline' : 'OK — no _meta baseline (pipeline <v14)');
    } else {
      warnings.forEach(w => console.warn(`WARN: ${w}`));
    }
    console.groupEnd();
  },

  /** Shorter inputs match almost everything and are not worth a full pass. */
  MIN_QUERY_LENGTH: 2,

  /** Cap on the hits a single query returns; a reached cap is disclosed. */
  SEARCH_LIMIT: 5000,

  /** Result count above which a batch export asks first. */
  BATCH_CONFIRM_ABOVE: 1000,

  // Built lazily: indexing the full texts is the most expensive startup step
  // and the home view never needs it.
  ensureIndex() {
    if (!this.index) this.buildIndex();
  },

  /**
   * Build the index once the first paint is done. Building it on the first
   * keystroke instead blocked the main thread exactly while the visitor was
   * typing; idle time before that is free.
   */
  _prewarmIndex() {
    const build = () => { try { this.ensureIndex(); } catch (e) { /* built on demand instead */ } };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(build, { timeout: 3000 });
    else if (typeof setTimeout === 'function') setTimeout(build, 1200);
  },

  /**
   * Every word of the holding, grouped by its initial, with the entries that
   * hold it. An entry is stored as one number, its rank times the size of
   * the holding plus its position, so sorting the numbers sorts by rank. The
   * rank is coarse and grows with the place of the word in the text, which puts
   * titles first.
   */
  buildIndex() {
    this.index = new Map();
    this.umlautWords = [];
    this.entries.forEach((e, i) => {
      const text = [
        e.title, e.originalTitle, e.fullBibliographicEntry,
        e.publisher, e.location, e.language, e.translator,
        (e.categories || []).join(' '),
      ].filter(Boolean).join(' ');
      const words = this._searchWords(`${text} ${this._foldedWords(text)}`);
      const seen = new Set();
      words.forEach((word, at) => {
        if (!word || seen.has(word)) return;
        seen.add(word);
        const rank = at && words.length > 9 ? Math.floor(8 / words.length * at + 1) : at;
        const initial = this._initial(word);
        if (!this.index.has(initial)) this.index.set(initial, new Map());
        const group = this.index.get(initial);
        if (!group.has(word)) {
          group.set(word, []);
          // Two letters such as "xü" would make "Xue" a search for every "xu".
          if (word.length > 2 && /[äöüå]/.test(word)) this.umlautWords.push(word);
        }
        group.get(word).push(rank * this.entries.length + i);
      });
    });
    this.nameWords = this.entries.map(({ title }) =>
      [/^[^,/]+, [^,/]+$/, /^[^,/]+, [^,/]+(?= \/ )/].map(name => this._queryWords((name.exec(title || '') || [''])[0])));
  },

  _initial(word) {
    return word[0].normalize('NFD')[0];
  },

  /** Letters no combining mark takes apart, in the spelling they share. */
  LETTERS: { ß: 'ss', æ: 'ae', œ: 'oe', ø: 'ö', ł: 'l', đ: 'd', ı: 'i' },

  /**
   * What a typed letter may stand for. ä, ö, ü and å have a plain and a
   * written-out spelling, so they stay letters of their own in the index:
   * folding "ue" to "u" as well would let "neue" find "neu".
   */
  SPELLINGS: {
    ä: '(?:[aä]|ae)', ö: '(?:[oö]|oe)', ü: '(?:[uü]|ue)', å: '(?:å|aa?)',
    ae: '(?:ä|[aäå]e)', oe: '(?:ö|[oö]e)', ue: '(?:ü|[uü]e)', aa: '(?:å|[aäå]{2})',
    a: '[aäå]', o: '[oö]', u: '[uü]',
  },

  _searchWords(text) {
    return text.toLowerCase().normalize('NFD')
      .replace(/([aou]\u0308|a\u030a)|\p{M}/gu, '$1').normalize('NFC')
      .replace(/[ßæœøłđı]/g, c => this.LETTERS[c])
      .split(/[\p{Z}\p{S}\p{P}\p{C}]+/u);
  },

  /**
   * The different words of a query or a title, each cut beyond the longest
   * word of the holding, because a pattern of unlimited length throws.
   */
  _queryWords(text) {
    return [...new Set(this._searchWords(this.foldQuery(text)).filter(Boolean).map(w => w.slice(0, 1000)))];
  },

  _spellings(word) {
    return word.replace(/aa(?!e)|[aou]e|[aouäöüå]/g, c => this.SPELLINGS[c]);
  },

  /**
   * The entries with a word that begins with the typed one. A word typed plain
   * or written out also counts as the umlaut word of the holding it spells, so
   * "Muller" finds "Mueller" because "Müller" stands there.
   */
  _wordHits(word) {
    const whole = new RegExp(`^${this._spellings(word)}$`, 'u');
    const words = [word, ...this.umlautWords.filter(w => whole.test(w))];
    const spelled = `^(?:${words.map(w => this._spellings(w)).join('|')})`;
    const start = new RegExp(spelled, 'u');
    const hits = new Map();
    for (const [w, stored] of this.index.get(this._initial(word)) || []) {
      if (!start.test(w)) continue;
      for (const n of stored) {
        const i = n % this.entries.length;
        if (!(hits.get(i) <= n)) hits.set(i, n);
      }
    }
    return { hits, whole: new RegExp(`${spelled}$`, 'u'), length: Math.min(...words.map(w => w.length)) };
  },

  /**
   * Positions of the entries that hold every word, ranked by the longest. The
   * page of a name, "Fischer, Johannes", comes before all others. Where there is
   * none, the sub-pages do, such as "Rilke, Rainer Maria / Essays". Titles of
   * works keep their rank, or translations titled "Amok" precede the original.
   */
  search(query) {
    const words = this._queryWords(query).map(word => this._wordHits(word));
    if (!words.length) return [];
    const [first, ...others] = [...words].sort((a, b) => b.length - a.length).map(word => word.hits);
    const ranked = [...first.keys()].filter(i => others.every(hits => hits.has(i)))
      .sort((a, b) => first.get(a) - first.get(b));
    const titled = part => ranked.filter(i => {
      const name = this.nameWords[i][part];
      return name.length === words.length && words.every((word, at) => word.whole.test(name[at]));
    });
    const pages = titled(0);
    const top = new Set(pages.length ? pages : titled(1));
    return [...top, ...ranked.filter(i => !top.has(i))].slice(0, this.SEARCH_LIMIT);
  },

  /**
   * Transliteration marks and apostrophes the charset treats as word
   * boundaries: ʾ and ʿ (ayn and hamza), the modifier apostrophes, the typed
   * apostrophes and the prime.
   */
  APOSTROPHE_MARKS: /['`´ʹʻʼʽʾʿˈ‘’‛′]/g,

  /**
   * The words of a text that carry such a mark, with the mark taken out.
   * "marʾah" would otherwise be indexed as "mar" and "ah", so the plain
   * spelling "marah" found nothing. The words with the mark stay indexed as
   * well, so a search for "Brien" still finds "O'Brien".
   */
  _foldedWords(text) {
    const words = String(text || '').match(/\S*['`´ʹʻʼʽʾʿˈ‘’‛′]\S*/g);
    return words ? words.map(word => this.foldQuery(word)).join(' ') : '';
  },

  foldQuery(text) {
    return String(text == null ? '' : text).replace(this.APOSTROPHE_MARKS, '');
  },

  // --- Routing ---
  /** Hashes that render into #view-page through Pages.render. */
  STATIC_PAGES: ['docs'],

  /**
   * Published hashes of earlier layouts, mapped to their place in the
   * Documentation page: the four single pages, then the About and Data pages
   * with their section anchors. #data/quality is the workbench and stays.
   */
  LEGACY_ROUTES: {
    methodology: 'docs/method',
    imprint: 'docs/imprint',
    jsonld: 'docs/playground',
    // The workbench is a sub-page of its own; its published hash stays valid.
    quality: 'data/quality',
    about: 'docs',
    'about/methodology': 'docs/method',
    'about/imprint': 'docs/imprint',
    data: 'docs/data',
    'data/model': 'docs/model',
    'data/spec': 'docs/spec',
    'data/downloads': 'docs/downloads',
    'data/playground': 'docs/playground',
  },

  /** Hashes that open the help dialog; help is no longer a section of a page. */
  HELP_ROUTES: ['help', 'about/help'],

  /** The data-quality workbench, a sub-page of its own under the former Data address. */
  QUALITY_ROUTE: 'data/quality',

  /** Where a published hash of an earlier layout lands now, or null. */
  _legacyTarget(hash) {
    if (this.LEGACY_ROUTES[hash]) return this.LEGACY_ROUTES[hash];
    const [slug, section, ...rest] = hash.split('/');
    // The card's playground link carries a page id after the section.
    if (slug === 'data' && section === 'playground') return ['docs', 'playground', ...rest].join('/');
    if (slug === 'about') return 'docs';
    if (slug === 'data' && hash !== this.QUALITY_ROUTE) return 'docs/data';
    return null;
  },

  /**
   * Scroll a rendered page section into view; the id is set by Pages. A route
   * to a section moves the focus to its heading the way an anchor would.
   *
   * On Back and Forward the browser restores its saved scroll position after
   * popstate, where the router runs, and that position can be the top of the
   * page. The section is therefore scrolled to once more in the next frame,
   * before it is painted. The browser's own restoration stays on, because the
   * result list lives from it.
   */
  _scrollToSection(section) {
    const el = document.getElementById(`sec-${section}`);
    if (!el) return;
    el.scrollIntoView({ block: 'start' });
    const hash = location.hash;
    if (typeof requestAnimationFrame === 'function') {
      requestAnimationFrame(() => {
        if (location.hash === hash && el.isConnected) el.scrollIntoView({ block: 'start' });
      });
    }
    const heading = el.querySelector('h2, h3');
    if (!heading) return;
    if (!heading.hasAttribute('tabindex')) heading.setAttribute('tabindex', '-1');
    heading.focus({ preventScroll: true });
  },

  /** Load a redirect target in place of the old address, so Back skips it. */
  _redirect(target) {
    location.replace(`#${target}`);
  },

  /** Fragments that address an element on the page rather than a route. */
  ELEMENT_FRAGMENTS: ['main-content'],

  /** Drop query, filters and the search field; every non-results route does. */
  _resetSearchState() {
    this.state.query = '';
    this.state.filters = {};
    if (typeof Records !== 'undefined') Records.fromParams(new URLSearchParams());
    const input = document.getElementById('search-input');
    if (input) input.value = '';
  },

  /**
   * The canonical address of a list: `records` first, then every other
   * parameter of the old address in its order. `browse` was the catalogue's
   * marker and `records` takes its place.
   */
  _recordsHash(params) {
    const rest = new URLSearchParams();
    for (const [key, value] of params) {
      if (key !== 'browse' && key !== 'records') rest.append(key, value);
    }
    const tail = rest.toString();
    return tail ? `records&${tail}` : 'records';
  },

  handleRoute() {
    const hash = location.hash.slice(1);
    // The skip link points at #main-content. Treating it as a route threw the
    // reader back to the start view, which is the opposite of skipping.
    if (this.ELEMENT_FRAGMENTS.includes(hash)) return;
    if (this._overview) {
      clearTimeout(this._searchTimer);
      if (hash || this._loadingRecords) this.init();
      return;
    }
    // Guard: skip if hash unchanged (avoids double-processing from popstate + hashchange)
    if (hash === this._lastHash) return;
    this._lastHash = hash;
    const params = new URLSearchParams(hash);
    // Back to a result route finds the place the reader left on its history
    // entry; read before a render replaces the entry's state.
    this._pendingSnapshot = typeof Records !== 'undefined' ? Records.fromHistory() : null;
    this.state.records = false;
    this.state.singleEntry = false;
    this.state.publicationId = null;
    this.state.customLabel = null;
    this._setResultsContext('');

    // Help is a dialog over the Documentation page, which held it before.
    if (this.HELP_ROUTES.includes(hash)) {
      this._helpPending = true;
      this._redirect('docs');
      return;
    }

    // Deep links of earlier layouts stay valid and land on their section.
    const legacy = this._legacyTarget(hash);
    if (legacy) {
      this._redirect(legacy);
      return;
    }

    if (hash === 'titles' && this.state.isLocal) {
      this._resetSearchState();
      const panel = document.createElement('section');
      panel.className = 'title-review';
      panel.innerHTML = '<h1 class="page-title">Publication review</h1><div role="status">Loading passages…</div>';
      document.getElementById('view-page').replaceChildren(panel);
      this.showView('page', { focus: false });
      this._focusViewStart();
      import('./title-review.js').then(({ review }) => {
        if (panel.isConnected && location.hash === '#titles') return review(panel);
      }).catch(() => {
        panel.lastElementChild.textContent = 'Could not load the local review list. Check the local export and reload this page.';
      });
      return;
    }

    // Data-quality workbench (curation view), rendered in the page frame
    if (hash === this.QUALITY_ROUTE) {
      this._resetSearchState();
      this.showView('page');
      Curate.render();
      return;
    }

    // Static content pages, optionally with a section anchor: '#docs/method'.
    // A move between sections of the page already shown only scrolls, so the
    // playground keeps its entry; a playground address with a page id renders.
    const [slug, section, ...rest] = hash.split('/');
    if (this.STATIC_PAGES.includes(slug)) {
      const shown = this.state.view === 'page' && Pages.isShown(slug);
      this._resetSearchState();
      // Rendered before the view switch, so the view focus finds its heading.
      if (!shown || rest.length) Pages.render(slug);
      this.showView('page');
      if (section) {
        this._scrollToSection(section);
      } else if (shown) {
        window.scrollTo(0, 0);
        this._focusViewStart();
      }
      if (this._helpPending) {
        this._helpPending = false;
        this.openHelp();
      }
      return;
    }

    // Records is the list, under #records with its query, filters, source
    // and sort as parameters. The catalogue's #browse and a bare #q= search
    // land there by replace, so Back skips the old form and every other
    // parameter rides along; a facet hash (#category=, #review=) stays as
    // cited. The record routes below keep their own addresses.
    const recordRoute = params.has('entry') || params.has('title') || params.has('print');
    if (!recordRoute && (params.has('browse') || (params.has('q') && !params.has('records')))) {
      this._redirect(this._recordsHash(params));
      return;
    }

    // Stats view — explore interface with optional sub-state in hash
    if (hash === 'stats' || hash.startsWith('stats/')) {
      this._resetSearchState();
      this.showView('stats');
      this._renderExploreLoading();
      this.ensureExploreLibs().then(() => {
        if (this.state.view !== 'stats') return;   // navigated away while loading
        Explore.render(this.entries);
        // Restore explore sub-state from hash if present
        if (hash.startsWith('stats/')) {
          const rest = hash.slice(6);
          const qIdx = rest.indexOf('?');
          const mode = qIdx >= 0 ? rest.slice(0, qIdx) : rest;
          const paramStr = qIdx >= 0 ? rest.slice(qIdx + 1) : '';
          Explore.restoreFromHash(mode, new URLSearchParams(paramStr));
        }
      }).catch(() => this._renderExploreError());
      return;
    }

    // Entry view — show in results with card expanded. `pub` names one
    // publication of the page, so a citation of it resolves to its block.
    if (params.has('entry')) {
      const pid = parseInt(params.get('entry'), 10);
      const entry = this.entryMap.get(pid);
      this._resetSearchState();
      this.state.singleEntry = !!entry;
      this.state.publicationId = entry ? params.get('pub') || null : null;
      this._publicationRevealed = null;
      this.state.page = 0;
      this.state.selectedId = null;
      this.filtered = entry ? [entry] : [];
      this.showView('results');
      // The sidebar and the chip bar would otherwise keep the state of the
      // result list this permalink was opened from.
      Facets.render(this.filtered);
      this.renderChips();
      if (entry) {
        this.renderResults();
        this.openCard(pid);
        this.revealPublication();
      } else {
        this._renderMissingPage('This page ID does not exist (it may have been a redirect).',
          { pageId: pid });
      }
      return;
    }

    // One print record, by the id of its object. Without print records here
    // the address resolves to nothing, in words that name no print source.
    if (params.has('print')) {
      this._resetSearchState();
      this.state.singleEntry = true;
      this.state.page = 0;
      this.state.selectedId = null;
      this.filtered = [];
      this.showView('results');
      Facets.render(this.filtered);
      this.renderChips();
      this._paneMode = false;
      this._setPaneLayout(false);
      this._hideListChrome();
      const list = document.getElementById('results-list');
      if (list) list.innerHTML = '';
      if (typeof Records !== 'undefined') Records.afterRender(null);
      if (typeof Records !== 'undefined') Records.openPrint(params.get('print'));
      else this._renderMissingMessage('This record address does not resolve here.');
      return;
    }

    // Redirect resolution
    if (params.has('title')) {
      const title = params.get('title');
      const redirects = (this.data && this.data.redirects) || {};
      const targetPid = redirects[title] || (this.titleMap && this.titleMap.get(title));
      if (targetPid) {
        location.hash = `entry=${targetPid}`;
        return;
      }
      // An unresolvable title used to fall through to the start view without a
      // word, which reads as a broken link rather than a missing page.
      this._resetSearchState();
      this.state.page = 0;
      this.state.selectedId = null;
      this.filtered = [];
      this.showView('results');
      Facets.render(this.filtered);
      this.renderChips();
      this._renderMissingPage('This page title does not exist (it may have been a redirect).',
        { title });
      return;
    }

    // Parse filters
    this.state.query = params.get('q') || '';
    this.state.filters = this.filtersFromParams(params);
    this.applySortFromParams(params);
    if (typeof Records !== 'undefined') Records.fromParams(params);

    const input = document.getElementById('search-input');
    if (input) input.value = this.state.query;

    const listed = params.has('records');
    if (listed || this.state.query || Object.keys(this.state.filters).length > 0) {
      this.state.records = true;
      // A route render reproduces a state that is already in the URL, so it
      // normalizes the hash rather than adding a second entry for it. A cited
      // facet hash keeps its form until the reader changes the list.
      this.applyFilters({ push: false, keepURL: !listed });
      this.showView('results');
    } else {
      this._pendingSnapshot = null;
      this.showView('home');
      Home.render(this.entries);
    }
  },

  /** Nothing on a single print record sorts, filters or exports. */
  _hideListChrome() {
    for (const id of ['list-defaults', 'batch-export-btn', 'load-more']) {
      const el = document.getElementById(id);
      if (el) el.classList.add('hidden');
    }
  },

  /**
   * Bring the publication a `pub` route names into view, once per route. The
   * block exists only after the page file arrived, so the card calls this
   * again after its late render; until then there is nothing to reveal.
   */
  revealPublication() {
    const slug = this.state.publicationId;
    if (!slug || this._publicationRevealed === slug || typeof document === 'undefined') return;
    const block = document.querySelector && document.querySelector('.publication-target');
    if (!block) return;
    this._publicationRevealed = slug;
    block.scrollIntoView({ block: 'start' });
    block.focus({ preventScroll: true });
  },

  /**
   * Message page for a permalink that resolves to nothing. A page whose
   * redirect is withheld under an open source-revision claim is not missing,
   * so once the claims are in, that claim replaces the message.
   */
  _renderMissingPage(message, target) {
    this._renderMissingMessage(message);
    if (!target || typeof Edit === 'undefined' || typeof Edit.sourceRevisionClaim !== 'function') {
      return;
    }
    const route = location.hash;
    this._ensureReconciliation().then(() => {
      if (location.hash !== route) return;
      const claim = Edit.sourceRevisionClaim(target.pageId, target.title);
      const list = document.getElementById('results-list');
      if (!claim || !list) return;
      const countEl = document.getElementById('results-count');
      if (countEl) countEl.textContent = 'Redirect withheld';
      list.innerHTML = `${Detail.withheldRedirectBlock(claim)}
        <p><a href="#">Back to the start page</a></p>`;
    });
  },

  _renderMissingMessage(message) {
    const countEl = document.getElementById('results-count');
    if (countEl) countEl.textContent = 'Not found';
    const exportBtn = document.getElementById('batch-export-btn');
    if (exportBtn) exportBtn.classList.add('hidden');
    const loadMore = document.getElementById('load-more');
    if (loadMore) loadMore.classList.add('hidden');
    // No list stands here, so nothing sorts, filters or has a default state.
    for (const id of ['list-defaults', 'sort-select', 'facets', 'mobile-filter-btn']) {
      const el = document.getElementById(id);
      if (el) el.classList.add('hidden');
    }
    const sortLabel = document.querySelector && document.querySelector('.sort-label');
    if (sortLabel) sortLabel.classList.add('hidden');
    this._paneMode = false;
    this._setPaneLayout(false);
    const list = document.getElementById('results-list');
    if (!list) return;
    list.innerHTML = `<div class="empty-state">
      <p class="missing-page-message"></p>
      <p><a href="#">Back to the start page</a></p>
    </div>`;
    list.querySelector('.missing-page-message').textContent = message;
  },

  // --- Explore libraries ---
  /** d3 first: topojson-client and d3-sankey both read the d3 global. */
  EXPLORE_SCRIPTS: ['vendor/d3.v7.min.js', 'vendor/topojson-client.min.js',
    'vendor/d3-sankey.min.js'],

  _loadScript(src) {
    return new Promise((resolve, reject) => {
      const el = document.createElement('script');
      el.src = src;
      el.onload = () => resolve();
      el.onerror = () => reject(new Error(`could not load ${src}`));
      document.body.appendChild(el);
    });
  },

  /**
   * The visualization stack is the largest asset on the site and only Explore
   * uses it, so every other visitor paid for it. Loaded on the first visit to
   * the route, in order, once.
   */
  ensureExploreLibs() {
    if (!this._exploreLibs) {
      this._exploreLibs = this.EXPLORE_SCRIPTS.reduce(
        (chain, src) => chain.then(() => this._loadScript(src)),
        Promise.resolve()
      );
      // A failed load must not poison the route forever; retry rebuilds it.
      this._exploreLibs.catch(() => { this._exploreLibs = null; });
    }
    return this._exploreLibs;
  },

  _renderExploreLoading() {
    const el = document.getElementById('view-stats');
    if (el) {
      el.innerHTML = `<div class="loading-indicator"><div class="loading-spinner"></div>
        <p>Loading visualizations&hellip;</p></div>`;
    }
  },

  _renderExploreError() {
    const el = document.getElementById('view-stats');
    if (!el) return;
    el.innerHTML = `<div class="empty-state" role="alert">
      <p>The visualization libraries could not be loaded.</p>
      <p>Search, filters and the entry lists work without them.</p>
      <p><button class="link-btn" data-act="retry-explore">Retry</button></p>
    </div>`;
  },

  // Filter keys the results route reads from the hash. `publisher`,
  // `translator` and the two year forms exist so that a selection made in
  // Explore can be handed over as an addressable result list.
  // `layer=publication` keeps the pages that carry a publication layer, the
  // list the start page's publication count opens.
  FILTER_KEYS: ['type', 'language', 'period', 'location', 'category',
    'publisher', 'translator', 'years', 'decade', 'review', 'layer'],

  NOT_RECORDED: 'Not recorded',

  /** An entry without a review object has a review state; it is undecided. */
  REVIEW_UNREVIEWED: 'unreviewed',

  /** Synthetic review value: the record carries open flags of its own. */
  REVIEW_FLAGGED: 'open-flags',

  /**
   * Review facet values an entry falls under; both axes may apply at once.
   * A flag raised on one of the page's publications is an open flag of the
   * page as much as one raised on the page record.
   */
  reviewValues(e) {
    const values = [(e.review && e.review.status) || this.REVIEW_UNREVIEWED];
    const flagged = (Array.isArray(e.reviewFlags) && e.reviewFlags.length)
      || (Array.isArray(e.publicationReviewFlags) && e.publicationReviewFlags.length);
    if (flagged) values.push(this.REVIEW_FLAGGED);
    return values;
  },

  /**
   * Words for a review value; the status keys come from the dataset. A
   * decision covers the fields its review object names, so where every entry
   * of a status was decided on the same fields the label names them.
   */
  reviewLabel(value) {
    if (value === this.REVIEW_FLAGGED) return 'Open review flags';
    // The card head names a status with the same word as the facet.
    const words = (typeof Detail !== 'undefined' && Detail.REVIEW_WORDS[value])
      || String(value).replace(/[_-]+/g, ' ');
    const scope = this._reviewScopes().get(value);
    if (scope) return `${scope} ${words}`;
    return words.charAt(0).toUpperCase() + words.slice(1);
  },

  /** Status → the field scope all its entries share, derived once per holding. */
  _reviewScopes() {
    if (this._reviewScopeCache && this._reviewScopeCache.entries === this.entries) {
      return this._reviewScopeCache.scopes;
    }
    const seen = new Map();
    for (const e of this.entries || []) {
      if (!e.review || !e.review.status || typeof Detail === 'undefined') continue;
      const scope = Detail.reviewScope(e.review);
      const known = seen.get(e.review.status);
      seen.set(e.review.status, known === undefined || known === scope ? scope : null);
    }
    const scopes = new Map([...seen].filter(([, scope]) => scope));
    this._reviewScopeCache = { entries: this.entries, scopes };
    return scopes;
  },

  /**
   * The values a page carries on one axis.
   *
   * A source page can document several publications, and the publication layer
   * states the year, language and place of each of them, so the page belongs
   * to every one of those values. The flat field describes the page as a whole
   * (on a multi-publication page effectively its first publication) and
   * answers only where the layer is absent. Filters, facet counts and the
   * Explore aggregations read the axis here, so a count and the list it opens
   * are built from the same rule.
   */
  _axisValues(union, flat) {
    if (Array.isArray(union) && union.length) return union;
    return flat == null || flat === '' ? [] : [flat];
  },

  yearValues(e) {
    return this._axisValues(e.publicationYears, e.year)
      .filter(year => Number.isFinite(year) && year > 0);
  },

  /** Languages of a page; a page without any is its own facet value. */
  languageValues(e) {
    const values = this._axisValues(e.publicationLanguages, e.language);
    return values.length ? values : [this.NOT_RECORDED];
  },

  placeValues(e) {
    return this._axisValues(e.publicationPlaces, e.location);
  },

  /** Periods of a page, one per publication year rather than one per page. */
  periodValues(e) {
    const years = this.yearValues(e);
    if (!(Array.isArray(e.publicationYears) && e.publicationYears.length) || !years.length) {
      return e.timePeriod ? [e.timePeriod] : [];
    }
    const periods = new Set();
    for (const year of years) {
      for (const [key, [lo, hi]] of Object.entries(PERIOD_BOUNDS)) {
        if (year >= lo && year <= hi) { periods.add(key); break; }
      }
    }
    return [...periods];
  },

  /** Decades of a page, once per decade even when two years share one. */
  decadeValues(e) {
    return [...new Set(this.yearValues(e).map(year => Math.floor(year / 10) * 10))];
  },

  filtersFromParams(params) {
    const filters = {};
    for (const key of this.FILTER_KEYS) {
      const values = params.getAll(key).filter(value => value !== '');
      if (!values.length) continue;
      filters[key] = (key === 'type' || key === 'language') && values.length > 1
        ? [...new Set(values)] : values[0];
    }
    return filters;
  },

  FILTER_LABELS: {
    type: 'Type', language: 'Language', period: 'Period', location: 'Location',
    category: 'Category', publisher: 'Publisher', translator: 'Translator',
    years: 'Years', decade: 'Decade', review: 'Review', layer: 'Pages',
  },

  LAYER_LABELS: { publication: 'with publications' },

  /** Inclusive [min, max] a `years` or `decade` filter value stands for. */
  yearBounds(filters) {
    if (filters.decade != null && filters.decade !== '') {
      const d = parseInt(filters.decade, 10);
      return Number.isFinite(d) ? [d, d + 9] : null;
    }
    if (!filters.years) return null;
    const [a, b] = String(filters.years).split('-');
    const lo = a ? parseInt(a, 10) : null;
    const hi = b ? parseInt(b, 10) : null;
    if (lo == null && hi == null) return null;
    return [Number.isFinite(lo) ? lo : -Infinity, Number.isFinite(hi) ? hi : Infinity];
  },

  // Sort values the hash may carry. 'triage' orders by data signal and needs
  // the triage artifact, which only the local edit mode loads.
  SORTS: ['relevance', 'year-asc', 'year-desc', 'title', 'triage'],

  /** Validated sort value for a hash parameter set; unknown values fall back. */
  sortFromParams(params) {
    const s = params.get('sort');
    if (!s || !this.SORTS.includes(s)) return 'relevance';
    if (s === 'triage' && !this.state.editMode) return 'relevance';
    return s;
  },

  /** True while the current result list is reproducible from the hash. */
  isAddressableResults() {
    return this.state.view === 'results'
      && (this.state.records || !!this.state.query || Object.keys(this.state.filters).length > 0);
  },

  /** Whether the wiki records stand in the list; a print-only source hides them. */
  showsList() {
    return typeof Records === 'undefined' || Records.showsWiki();
  },

  applySortFromParams(params) {
    this.state.sort = this.sortFromParams(params);
    const sel = document.getElementById('sort-select');
    if (sel) sel.value = this.state.sort;
  },

  /**
   * Write the current state to the URL.
   *
   * A user-triggered state change is a place the Back button must return to,
   * so it pushes. Renders that only reproduce a state already in the URL
   * normalize it with replaceState; pushing there filled the history with
   * duplicates and made Back leave the application after one interaction.
   */
  updateURL(push) {
    const params = new URLSearchParams();
    if (this.state.query) params.set('q', this.state.query);
    for (const [k, v] of Object.entries(this.state.filters)) {
      for (const value of Array.isArray(v) ? v : [v]) params.append(k, value);
    }
    if (typeof Records !== 'undefined') Records.writeParams(params);
    // Default sort stays out of the URL, so unsorted views keep clean hashes.
    if (this.state.sort && this.state.sort !== 'relevance') params.set('sort', this.state.sort);
    const rest = params.toString();
    // Every list is written as #records[&…]; the start view has no hash.
    const listed = this.state.records || rest !== '';
    const hash = listed ? (rest ? `records&${rest}` : 'records') : '';
    const url = hash ? `#${hash}` : location.pathname;
    if (push && hash !== this._lastHash) history.pushState(null, '', url);
    else history.replaceState(null, '', url);
    // Keep the route guard in sync: neither call fires a hashchange, so
    // without this the next navigation back to the very hash we wrote
    // (for example '' for home) would be swallowed as "unchanged".
    this._lastHash = hash;
  },

  // --- Filtering ---
  /**
   * True while the entry passes every filter in `f`. The year, language,
   * period and place axes read every publication of the page, so a page whose
   * second edition is from 1960 is in the 1960s and a page carrying a German
   * and an Arabic publication is under both languages.
   */
  _matchesFilters(e, f, bounds) {
    if (f.type && !(Array.isArray(f.type) ? f.type : [f.type]).includes(e.entryType)) return false;
    if (f.language && !(Array.isArray(f.language) ? f.language : [f.language])
      .some(value => this.languageValues(e).includes(value))) return false;
    if (f.period && !this.periodValues(e).includes(f.period)) return false;
    if (f.location && !this.placeValues(e).includes(f.location)) return false;
    if (f.publisher && e.publisher !== f.publisher) return false;
    if (f.translator && !translatorKeys(e).includes(f.translator)) return false;
    if (bounds && !this.yearValues(e).some(year => year >= bounds[0] && year <= bounds[1])) return false;
    if (f.category && !(e.categories || []).includes(f.category)) return false;
    if (f.review && !this.reviewValues(e).includes(f.review)) return false;
    if (f.layer === 'publication' && !(Number(e.publicationCount) > 0)) return false;
    return true;
  },

  _applyFilterSet(entries, filters) {
    const bounds = this.yearBounds(filters);
    return entries.filter(e => this._matchesFilters(e, filters, bounds));
  },

  /** Entries the query alone selects; the whole corpus when there is none. */
  _queryBase() {
    const q = this.state.query;
    if (q && q.length >= this.MIN_QUERY_LENGTH) {
      this.ensureIndex();
      const indices = this.search(q);
      this._searchCapped = indices.length >= this.SEARCH_LIMIT;
      return indices.map(i => this.entries[i]);
    }
    this._searchCapped = false;
    return this.entries;
  },

  /**
   * Entry set a facet group counts against: every active filter except its
   * own. Counting against the fully filtered set instead made a facet collapse
   * to its own selection, so no second value of that facet was reachable.
   */
  facetCandidates(filterKey) {
    const others = {};
    for (const [k, v] of Object.entries(this.state.filters)) {
      if (k !== filterKey) others[k] = v;
    }
    return this._applyFilterSet(this._filterBase || this.entries, others);
  },

  applyFilters(opts) {
    this._filterBase = this._queryBase();
    this.filtered = this._applyFilterSet(this._filterBase, this.state.filters);

    this.sortEntries();
    this.state.page = 0;
    this.state.selectedId = null;
    if (!(opts && opts.keepURL)) this.updateURL(opts ? opts.push : false);
    this.renderResults();
    Facets.render(this.filtered);
    this.renderChips();
  },

  sortEntries() {
    // Sort in place — filtered is always a fresh copy from applyFilters()
    const s = this.state.sort;
    if (s === 'year-asc') {
      this.filtered.sort((a, b) => (a.year ?? Infinity) - (b.year ?? Infinity));
    } else if (s === 'year-desc') {
      this.filtered.sort((a, b) => (b.year ?? -Infinity) - (a.year ?? -Infinity));
    } else if (s === 'title') {
      this.filtered.sort((a, b) => (a.title || '').localeCompare(b.title || ''));
    } else if (s === 'triage') {
      // Edit-mode only: most urgent data signal first (census, verify flags,
      // llm, missing). Attention ordering, not a quality ranking; ties keep
      // their previous order (Array.prototype.sort is stable).
      this.filtered.sort((a, b) => Edit.triageRank(a.sourcePageId) - Edit.triageRank(b.sourcePageId));
    }
  },

  // --- Views ---
  showView(view, opts) {
    const changed = this.state.view !== view;
    this.state.view = view;
    if (view !== 'results') this.closeMobileFacets();
    document.getElementById('view-home').classList.toggle('hidden', view !== 'home');
    document.getElementById('view-results').classList.toggle('hidden', view !== 'results');
    document.getElementById('view-stats').classList.toggle('hidden', view !== 'stats');
    document.getElementById('view-page').classList.toggle('hidden', view !== 'page');

    // Sidebar only on results view; the mobile opener follows it, because a
    // filter button on a page without a result list filters nothing. A
    // permalink is one record: there is nothing to sort and every facet would
    // offer the single value the record already shows.
    const listControls = view === 'results' && !this.state.singleEntry;
    document.getElementById('facets').classList.toggle('hidden', !listControls);
    const mobileBtn = document.getElementById('mobile-filter-btn');
    if (mobileBtn) mobileBtn.classList.toggle('hidden', !listControls);
    for (const el of [document.getElementById('sort-select'),
      document.querySelector('.sort-label')]) {
      if (el) el.classList.toggle('hidden', !listControls);
    }

    // Hide header search on home (home has its own prominent search)
    document.querySelector('.header-search').classList.toggle('hidden', view === 'home');

    // Filter chips only on results view
    const chips = document.getElementById('filter-chips');
    if (view !== 'results') chips.innerHTML = '';

    // Nav active state
    const slug = location.hash.slice(1).split('/')[0];
    document.getElementById('nav-home').classList.toggle('active', view === 'home');
    // Every list and every record route is Records, permalinks included.
    document.getElementById('nav-records').classList.toggle('active', view === 'results');
    document.getElementById('nav-stats').classList.toggle('active', view === 'stats');
    document.getElementById('nav-docs').classList.toggle('active',
      view === 'page' && slug === 'docs');

    this._updateEditToggleVisibility();

    // Update search placeholder
    const input = document.getElementById('search-input');
    input.placeholder = `Full-text search, ${this.entries.length.toLocaleString('en')} records…`;

    // Dynamic page title
    this._updateTitle(view);

    // Hash navigation replaces the page without a document load, so nothing
    // announces the new view. Only on a real view change, and never while the
    // caller is keeping the focus somewhere deliberate (typing in the search).
    if (changed && !(opts && opts.focus === false)) this._focusViewStart();
  },

  _focusViewStart() {
    const containers = { home: 'view-home', results: 'view-results',
      stats: 'view-stats', page: 'view-page' };
    const container = document.getElementById(containers[this.state.view]);
    const target = (container && container.querySelector('h1'))
      || document.getElementById('main-content');
    if (!target || typeof target.focus !== 'function') return;
    if (!target.hasAttribute('tabindex')) target.setAttribute('tabindex', '-1');
    target.focus({ preventScroll: true });
  },

  // Edit is a card-level action: only the views that actually show entry
  // cards (or lead straight to them) offer the toggle.
  EDIT_VIEWS: ['home', 'results'],

  _updateEditToggleVisibility() {
    const btn = document.getElementById('edit-toggle');
    if (!btn) return;
    const hash = location.hash.slice(1);
    // A print record is reviewed in the workbench, not in edit mode.
    const usable = (this.EDIT_VIEWS.includes(this.state.view) && !hash.startsWith('print='))
      || (this.state.view === 'page' && hash === this.QUALITY_ROUTE);
    btn.style.display = usable ? '' : 'none';
  },

  // The <title> of index.html carries the same string; a test holds the two
  // together.
  BASE_TITLE: 'Klawiter \u2014 Stefan Zweig Bibliography',

  // The single place that sets document.title; Pages must not set it too,
  // or the two sources drift apart.
  _updateTitle(view) {
    const base = this.BASE_TITLE;
    const titles = {
      home: base,
      stats: `Explore \u2014 ${base}`,
    };
    if (titles[view]) { document.title = titles[view]; return; }
    if (view === 'page') {
      const hash = location.hash.slice(1);
      if (hash === 'titles' && this.state.isLocal) { document.title = `Publication review — ${base}`; return; }
      if (hash === this.QUALITY_ROUTE) { document.title = `Data Quality \u2014 ${base}`; return; }
      const labels = { docs: 'Documentation' };
      const page = hash.split('/')[0];
      document.title = labels[page] ? `${labels[page]} \u2014 ${base}` : base;
      return;
    }
    if (view === 'results') {
      const f = this.state.filters;
      // A workbench list names itself; it has no filter state to derive from.
      if (this.state.customLabel) {
        document.title = `${this.state.customLabel} — ${base}`;
        return;
      }
      // A permalink names its entry, the way the tab of a record page would.
      if (this.state.singleEntry && this.filtered.length === 1) {
        document.title = `${this.filtered[0].title || 'Untitled'} \u2014 ${base}`;
        return;
      }
      if (f.type) { document.title = `${this._filterDisplay('type', f.type)} \u2014 ${base}`; return; }
      if (this.state.query) { document.title = `\u201c${this.state.query}\u201d \u2014 ${base}`; return; }
      // Named as its navigation item, so the tab and the header say one thing.
      document.title = `Records \u2014 ${base}`;
      return;
    }
    document.title = base;
  },

  // --- Results ---
  renderResults() {
    if (!this.showsList()) {
      // A print-only source: the wiki list steps aside and Records draws
      // the print records in their own section.
      const list = document.getElementById('results-list');
      if (list) list.innerHTML = '';
      const loadMore = document.getElementById('load-more');
      if (loadMore) loadMore.classList.add('hidden');
      this._paneMode = false;
      this._setPaneLayout(false);
      this._afterList();
      return;
    }
    const total = this.filtered.length;
    const end = Math.min((this.state.page + 1) * this.state.pageSize, total);
    const visible = this.filtered.slice(0, end);

    const countEl = document.getElementById('results-count');
    countEl.textContent = this._resultsLabel(total);

    // Kept for the neighbour navigation of a card opened by permalink later
    // in the session; the permalink route itself renders a list of one.
    if (!this.state.singleEntry) {
      this._listIds = this.filtered.map(entry => entry.sourcePageId);
    }

    // Show/hide batch export button, and say what it would export
    const exportBtn = document.getElementById('batch-export-btn');
    if (exportBtn) {
      exportBtn.classList.toggle('hidden', total === 0);
      const label = document.getElementById('batch-export-label');
      if (label) label.textContent = this._batchExportLabel();
    }

    // The note on the default state describes the values, so it goes with them.
    const defaults = document.getElementById('list-defaults');
    if (defaults) defaults.classList.toggle('hidden', total === 0);

    const list = document.getElementById('results-list');
    this._paneMode = total > 0 && this._paneWanted();
    this._setPaneLayout(this._paneMode);
    if (total === 0) {
      list.innerHTML = this._emptyStateHtml();
      document.getElementById('load-more').classList.add('hidden');
      this._afterList();
      return;
    }
    // The list is rewritten, so a header holding the focus is found again by
    // its entry afterwards rather than leaving the focus on the body.
    const focused = this._focusedListPid();
    list.innerHTML = visible.map(e => this.renderCard(e)).join('');
    if (this._paneMode) {
      const keep = visible.some(e => e.sourcePageId === this.state.selectedId);
      this.selectEntry(keep ? this.state.selectedId : visible[0].sourcePageId);
    } else if (total === 1 && !this.state.singleEntry) {
      // A list of one is its card; the permalink route opens its own.
      this.openCard(visible[0].sourcePageId);
    }
    const header = this._listHeader(focused);
    this._setListStop(header || this._listHeader(this.state.selectedId));
    if (header) header.focus({ preventScroll: true });
    this._scheduleReconciliation();

    document.getElementById('load-more').classList.toggle('hidden', end >= total);
    this._afterList();
  },

  /**
   * Hand the rendered list to Records: its source control, its print
   * records, and the place Back returns to, taken once per route.
   */
  _afterList() {
    if (typeof Records === 'undefined') return;
    const snapshot = this._pendingSnapshot;
    this._pendingSnapshot = null;
    Records.afterRender(snapshot);
  },

  /**
   * Width from which the selected result's card stands beside the list
   * rather than under its title (styles.css, .results-body.has-pane). Below
   * it the facet sidebar and the list leave the card less than the width at
   * which its labels share one column.
   */
  PANE_QUERY: '(min-width: 75rem)',

  /** True where a list (not the permalink record) has room for the pane. */
  _paneWanted() {
    return !this.state.singleEntry && typeof window !== 'undefined'
      && typeof window.matchMedia === 'function' && window.matchMedia(this.PANE_QUERY).matches;
  },

  _setPaneLayout(on) {
    const body = document.getElementById('results-body');
    if (body) body.classList.toggle('has-pane', on);
    if (on) return;
    const pane = document.getElementById('reading-pane');
    if (pane) {
      pane.innerHTML = '';
      pane.hidden = true;
    }
  },

  /** The header of a result in the list, by its entry. */
  _listHeader(pageId) {
    if (pageId == null || typeof document === 'undefined' || !document.querySelector) return null;
    return document.querySelector(`#results-list .entry-card[data-pid="${pageId}"] .card-header`);
  },

  _focusedListPid() {
    const active = typeof document !== 'undefined' ? document.activeElement : null;
    const header = active && active.closest ? active.closest('#results-list .card-header') : null;
    const card = header && header.closest('.entry-card');
    return card ? parseInt(card.dataset.pid, 10) : null;
  },

  /**
   * Put one result's full card into the reading pane and mark it in the list.
   * The list does not move: the pane is sticky and scrolls on its own, so the
   * reader keeps the place they chose from.
   */
  selectEntry(pageId) {
    const entry = this.entryMap.get(pageId);
    const pane = document.getElementById('reading-pane');
    if (!entry || !pane) return;
    this.state.selectedId = pageId;
    for (const card of document.querySelectorAll('#results-list .entry-card')) {
      const on = parseInt(card.dataset.pid, 10) === pageId;
      card.classList.toggle('card-selected', on);
      const header = card.querySelector('.card-header');
      if (!header) continue;
      if (on) header.setAttribute('aria-current', 'true');
      else header.removeAttribute('aria-current');
    }
    pane.innerHTML = this._paneCardHtml(entry);
    pane.hidden = false;
    pane.scrollTop = 0;
    // The card is the first place reconciliation data shows up, as in the list.
    if (Edit.reconciliation === null) {
      this._ensureReconciliation().then(() => {
        if (this.state.selectedId === pageId) Edit._rerender(pageId);
      });
    }
  },

  /**
   * The card of the reading pane. It carries the ids the inline card carries
   * (card-<pid>, card-detail-<pid>), because the edit layer and the late
   * renders find the card of an entry by them; in pane mode the list items
   * carry none.
   */
  _paneCardHtml(e) {
    const pid = e.sourcePageId;
    const [prev, next] = this._cardNeighbours(pid);
    const nav = prev != null || next != null ? `<div class="card-nav">
      <button type="button" class="card-nav-btn" data-act="card-prev"${prev == null ? ' hidden' : ''}>Previous</button>
      <button type="button" class="card-nav-btn" data-act="card-next"${next == null ? ' hidden' : ''}>Next</button>
    </div>` : '';
    return `<article class="pane-card" id="card-${pid}" data-pid="${pid}"
        aria-labelledby="pane-title-${pid}">
      <div class="pane-head">${this._headHtml(e, `pane-title-${pid}`)}</div>
      ${nav}
      <div class="pane-detail" id="card-detail-${pid}">${Detail.renderInline(e)}</div>
    </article>`;
  },

  // --- Card head ---
  /**
   * The head of an open wiki card as RecordCard.head draws it: the record
   * identifier as its permalink, the wiki page as source sign, the title with
   * the chain of its value, the type as the one type badge, the page kind and
   * the record's review state with its producer, in words.
   */
  headModel(e) {
    const pid = e.sourcePageId;
    const id = e['@id'] || `klawiter:entry/${pid}`;
    const title = e.title || 'Untitled';
    let titleValue = null;
    if (typeof Detail !== 'undefined' && typeof Detail._valueChain === 'function') {
      titleValue = Object.assign({ text: title, chainId: `chain-head-${pid}-title` },
        Detail._valueChain('title', e, { text: title }));
    }
    return {
      kind: 'wiki', id, permalink: `#entry=${pid}`,
      sourceSign: { label: `Wiki page ${pid}`, pageId: pid },
      title, type: this.typeLabel(e.entryType), position: this._pageKindLine(e),
      titleValue, review: this._headReview(e),
    };
  },

  /**
   * The review state of a record in the words of the review chip: a session
   * edit, no review, or the decision with what it covers and who made it. An
   * open authority claim on the page reads "contested" beside it.
   */
  _headReview(e) {
    const st = typeof Edit !== 'undefined' && typeof Edit.entryStatus === 'function'
      ? Edit.entryStatus(e.sourcePageId) : { pending: false };
    if (st.pending) return { state: 'edited' };
    const review = e.review;
    const dataset = review && review.status;
    const open = typeof Detail !== 'undefined' && dataset !== 'contested'
      ? Detail._openAuthorityClaims(e).length > 0 : false;
    if (!dataset) return { state: 'not-reviewed', contested: open };
    const word = Detail.REVIEW_WORDS[dataset] || String(dataset).replace(/[_-]+/g, ' ');
    const scope = Detail.reviewScope(review);
    const producer = Detail.decisionProducer(review);
    return {
      state: scope ? `${scope} ${word}` : word,
      producer: producer ? `${dataset === 'proposed' ? 'by' : 'decided by'} ${producer}` : '',
      contested: open,
    };
  },

  /**
   * One head of an open card, in the reading pane or in the list. The title
   * chain is registered beside the page's own chains (Detail._chains), under a
   * key of its own, so a late re-render of the card body keeps it.
   *
   * Deliberate shortcut: RecordCard.head takes no attributes for its title,
   * so the language of a romanised title and the id the card is labelled by
   * are set on the h2 it draws. Upgrade path: a `titleAttrs` field of the head
   * model in record-card.js.
   */
  _headHtml(e, titleId) {
    const pid = e.sourcePageId;
    const model = this.headModel(e);
    if (model.titleValue && model.titleValue.chain && typeof Detail !== 'undefined' && Detail._chains) {
      const r = { key: 'title', label: 'Title', idBase: `${model.id}-title`, values: [model.titleValue] };
      Detail._chains.set(`head:${pid}`, {
        model: { kind: 'wiki', id: model.id, sourceText: { text: e.fullBibliographicEntry || '' } },
        chains: new Map([[RecordCard.chainId(r, model.titleValue, 0), { r, i: 0 }]]),
      });
    }
    const label = e.pageKind === 'author-page' ? '<div class="card-title-label">Author</div>' : '';
    const head = RecordCard.head(model).replace('<h2 class="rc-title">',
      `<h2 class="rc-title"${titleId ? ` id="${titleId}"` : ''}${titleAttrs(e, e.title)}>`);
    const hint = this.state.editMode && typeof Edit.cardHint === 'function' ? Edit.cardHint(pid) : '';
    return `${label}${head}${hint ? `<div class="card-meta">${hint}</div>` : ''}`;
  },

  /**
   * The header of a result in a list: closed, a line that opens the card;
   * open, the card's head. An open head holds links and buttons, so it is a
   * labelled group, not a button with controls nested inside.
   */
  _cardHeaderHtml(e, open) {
    const pid = e.sourcePageId;
    if (open) {
      return `<div class="card-header card-header-open" tabindex="-1" role="group"
          aria-labelledby="head-title-${pid}">${this._headHtml(e, `head-title-${pid}`)}</div>`;
    }
    const title = hlEsc(e.title || 'Untitled', this.state.query);
    return `<div class="card-header" tabindex="-1" role="button" aria-expanded="false"
         aria-controls="card-detail-${pid}">
      <div class="card-title"${titleAttrs(e, e.title)}>${title}</div>
      <div class="card-meta">${this.listMeta(e)}</div>
    </div>`;
  },

  /** Follow the pane breakpoint when the window crosses it. */
  _watchPaneWidth() {
    if (typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia(this.PANE_QUERY);
    const onChange = () => {
      if (this.state.view !== 'results' || this.state.singleEntry || !this.filtered.length) return;
      // The card the reader has open travels with the layout.
      const open = document.querySelector('#results-list .entry-card.card-expanded');
      const pid = this._paneMode ? this.state.selectedId
        : (open ? parseInt(open.dataset.pid, 10) : null);
      if (pid != null) this.state.selectedId = pid;
      this.renderResults();
      if (!this._paneMode && pid != null) this.openCard(pid);
    };
    if (query.addEventListener) query.addEventListener('change', onChange);
    else if (query.addListener) query.addListener(onChange);
  },

  // A letter of any script but Latin. The source romanises every title, so
  // such a query cannot match and the empty list has to say why.
  _NON_LATIN_RE: /(?!\p{Script=Latin})\p{L}/u,

  /** The empty result list: what found nothing, why, and the way back. */
  _emptyStateHtml() {
    const query = this.state.query || '';
    const q = query ? ` for “${esc(query)}”` : '';
    const active = Object.keys(this.state.filters).length > 0 || !!query;
    const clear = active
      ? '<p><button class="link-btn" data-act="clear-all">Clear all filters</button></p>'
      : '';
    const script = this._NON_LATIN_RE.test(query)
      ? `<p class="empty-state-hint">The search covers the full text of every entry,
        and the source records titles in romanised form: search for
        “Shakhmatnaia novella”, not “Шахматная новелла”.</p>`
      : '';
    return `<div class="empty-state">
        <p>No results${q}.</p>
        ${script}
        ${clear}
      </div>`;
  },

  /**
   * Roving tabindex over the card headers, as the workbench queue has it: the
   * list is one tab stop that lands on the header the walk is on, the arrows
   * and j/k move inside it, and the next Tab leaves the list instead of
   * stepping through fifty headers.
   */
  _setListStop(header) {
    const headers = [...document.querySelectorAll('#results-list .card-header')];
    const stop = header || headers.find(el => el.tabIndex === 0) || headers[0];
    for (const el of headers) el.tabIndex = el === stop ? 0 : -1;
  },

  /**
   * Progress and outcome of the batch export, on the button that started it:
   * the export fetches a publication file per page, and afterwards the number
   * of citations differs from the number of pages, so it is stated.
   */
  _batchExportState(state) {
    const btn = document.getElementById('batch-export-btn');
    const label = document.getElementById('batch-export-label');
    if (!btn || !label) return;
    if (!state.done) {
      btn.disabled = true;
      btn.setAttribute('aria-busy', 'true');
      label.textContent = `Preparing ${state.loaded.toLocaleString('en')} of ${state.total.toLocaleString('en')}…`;
      return;
    }
    btn.disabled = false;
    btn.removeAttribute('aria-busy');
    const n = state.citations;
    label.textContent = `${n.toLocaleString('en')} citation${n === 1 ? '' : 's'} exported`;
    clearTimeout(this._batchExportTimer);
    this._batchExportTimer = setTimeout(() => {
      label.textContent = this._batchExportLabel();
    }, 4000);
  },

  /**
   * The batch export cites every publication of a listed entry, also those
   * outside the active filters, so the label counts entries and says so.
   */
  _batchExportLabel() {
    const n = this.filtered.length;
    return `Export all publications of ${n.toLocaleString('en')} ${n === 1 ? 'entry' : 'entries'} as BibTeX`;
  },

  renderCard(e) {
    // No source-text snippet here: it duplicated the start of the full
    // bibliographic entry shown on expansion. Title plus meta identify the card.
    // Beside the reading pane a result is a line that selects; the card it
    // selects stands in the pane (_paneCardHtml) under the ids of this one.
    if (this._paneMode) {
      return `<div class="entry-card" data-pid="${e.sourcePageId}">
        <div class="card-header" tabindex="-1" role="button" aria-controls="reading-pane">
          <div class="card-title"${titleAttrs(e, e.title)}>${hlEsc(e.title || 'Untitled', this.state.query)}</div>
          <div class="card-meta">${this.listMeta(e)}</div>
        </div>
      </div>`;
    }
    // The permalink is one record, read open; a list result opens on demand.
    return `<div class="entry-card" id="card-${e.sourcePageId}" data-pid="${e.sourcePageId}">
      ${this._cardHeaderHtml(e, this.state.singleEntry)}
      <div class="card-nav" hidden>
        <button type="button" class="card-nav-btn" data-act="card-prev" hidden>Previous</button>
        <button type="button" class="card-nav-btn" data-act="card-next" hidden>Next</button>
        <button type="button" class="card-nav-btn" data-act="card-close" hidden>Close</button>
      </div>
      <div class="card-detail hidden" id="card-detail-${e.sourcePageId}"></div>
    </div>`;
  },

  /** The value line of a list result; the edit layer rewrites it here. */
  cardMeta(e) {
    return this.listMeta(e);
  },

  /**
   * The value line of a result: year, language, place, type, publisher with
   * extent, as data and nothing else. A state that holds for most records
   * (a decided place authority, its producer) belongs to the card; the line
   * names only a state a reader has to act on, as one marker word.
   *
   * The line is plain text throughout, so a result reads as one line rather
   * than as a card with a filled chip on it; colour stays with the states a
   * reader has to act on (matrix gap, contested claim, edit-mode triage hint).
   * A page documenting several publications has no single year, language,
   * place, publisher or extent, so the triade would describe a publication
   * that does not exist and its count takes that place.
   */
  listMeta(e) {
    const items = [];
    const type = ENTRY_TYPE_LABELS[e.entryType] || e.entryType;
    const several = !!e.pageKind && e.pageKind !== 'single-publication';
    if (several) {
      items.push(`<span class="card-meta-text">${esc(type)}</span>`);
      items.push(`<span class="card-meta-text">${this._publicationCountLabel(e)}</span>`);
      const match = this._matchingPublicationText(e);
      if (match) items.push(`<span class="card-meta-text card-match">${match}</span>`);
    } else {
      for (const value of [e.year, e.language, e.location]) {
        if (value) items.push(`<span class="card-meta-text">${esc(String(value))}</span>`);
      }
      items.push(`<span class="card-meta-text">${esc(type)}</span>`);
      const parts = [];
      if (e.publisher) parts.push(esc(e.publisher));
      if (e.pageCount) parts.push(e.pageCount + ' pp.');
      if (parts.length) items.push(`<span class="card-secondary">${parts.join(', ')}</span>`);
    }
    items.push(this._listMarker(e));
    return this._withTriage(items, e);
  },

  _withTriage(items, e) {
    if (this.state.editMode) {
      const triage = Edit.cardHint(e.sourcePageId);
      if (triage) items.push(triage);
    }
    // The items are separate fields, set apart by the gap of the line (see
    // styles.css); a drawn separator wrapped into a dangling mark on a phone.
    return items.join('');
  },

  /**
   * The one state word a result line carries: "contested" where the record's
   * review is contested or the page carries an open authority claim, and in
   * edit mode "edited" for an unsaved session edit. What is contested is the
   * tooltip, and for a screen reader the hidden rest of the phrase; the
   * readings and the evidence stand in the card.
   */
  _listMarker(e) {
    const st = Edit.entryStatus(e.sourcePageId);
    if (st.pending) {
      return '<span class="card-marker" title="Edited in this session, not yet saved">edited'
        + '<span class="visually-hidden"> in this session, unsaved</span></span>';
    }
    let phrase = '';
    if (e.review && e.review.status === 'contested') {
      const scope = Detail.reviewScope(e.review);
      phrase = `${scope ? scope.toLowerCase() : 'review'} contested, decision open`;
    } else {
      const nouns = [...new Set(Detail._openAuthorityClaims(e)
        .map(claim => Detail.CLAIM_NOUNS[claim.entityType] || 'authority'))];
      if (nouns.length) phrase = `open ${nouns.join(' and ')} claim`;
    }
    if (!phrase) return '';
    return `<span class="card-marker" title="${esc(`${phrase.charAt(0).toUpperCase()}${
      phrase.slice(1)}. The card shows the readings and their evidence.`)}">contested<span
      class="visually-hidden">: ${esc(phrase)}</span></span>`;
  },

  /** Filter axes a single publication answers on its own. */
  PUBLICATION_AXES: ['language', 'period', 'location', 'years', 'decade'],

  /**
   * Whether one publication answers the active filters of the publication
   * axes, or null where none is active. Type, category, publisher and
   * review belong to the page and are not asked here.
   */
  publicationMatches(pub) {
    const f = this.state.filters || {};
    if (this.state.singleEntry
        || !this.PUBLICATION_AXES.some(key => f[key] != null && f[key] !== '')) return null;
    const year = Number(pub.year);
    if (f.language) {
      const wanted = Array.isArray(f.language) ? f.language : [f.language];
      if (!wanted.includes(pub.language || this.NOT_RECORDED)) return false;
    }
    const bounds = this.yearBounds(f);
    if (bounds && !(Number.isFinite(year) && year >= bounds[0] && year <= bounds[1])) return false;
    if (f.period) {
      const range = PERIOD_BOUNDS[f.period];
      if (!range || !(year >= range[0] && year <= range[1])) return false;
    }
    if (f.location && !this._publicationPlaces(pub).includes(f.location)) return false;
    return true;
  },

  /** The places of a publication, the container's where the imprint has none. */
  _publicationPlaces(pub) {
    if (Array.isArray(pub.places) && pub.places.length) return pub.places;
    return pub.container && pub.container.place ? [pub.container.place] : [];
  },

  /**
   * What the result line says about a multi-publication page under a filter
   * that selects some of its publications: year, language and place of the
   * one that matched. Before the page file is in, the line names the values
   * of the page that answered the filter, and the file is fetched so the
   * line can name the publication itself.
   */
  _matchingPublicationText(e) {
    const f = this.state.filters || {};
    if (!this.PUBLICATION_AXES.some(key => f[key] != null && f[key] !== '')) return '';
    const state = typeof Detail !== 'undefined' ? Detail._publicationState(e) : null;
    if (state && state.status === 'ready') {
      const matching = state.publications.filter(pub => this.publicationMatches(pub));
      if (!matching.length || matching.length === state.publications.length) return '';
      const first = matching[0];
      const values = [first.yearRaw || first.year, first.language,
        this._publicationPlaces(first).join(', ')].filter(Boolean).map(v => esc(String(v)));
      const more = matching.length > 1 ? ` and ${matching.length - 1} more` : '';
      return `matching ${values.join(', ')}${more}`;
    }
    if (state && state.status === 'idle') {
      Detail.loadPublications(e).then(() => this.refreshCardMeta(e.sourcePageId));
    }
    const values = [];
    const bounds = this.yearBounds(f);
    if (bounds) values.push(...this.yearValues(e).filter(y => y >= bounds[0] && y <= bounds[1]));
    if (f.language) {
      const wanted = Array.isArray(f.language) ? f.language : [f.language];
      values.push(...this.languageValues(e).filter(value => wanted.includes(value)));
    }
    if (f.location && this.placeValues(e).includes(f.location)) values.push(f.location);
    return values.length ? `matching ${values.map(v => esc(String(v))).join(', ')}` : '';
  },

  /** Rewrite the head line of a rendered card after data it reads arrived. */
  refreshCardMeta(pid) {
    if (typeof document === 'undefined' || !document.querySelector) return;
    const entry = this.entryMap.get(pid);
    if (!entry) return;
    // The list line of a closed result, the head of an open one, and while
    // the entry stands in the pane the head of its card there.
    const line = document.querySelector(
      `#results-list .entry-card[data-pid="${pid}"] .card-header[role="button"] > .card-meta`);
    if (line) line.innerHTML = this.listMeta(entry);
    const open = document.querySelector(`#results-list .entry-card[data-pid="${pid}"] .card-header-open`);
    if (open) this._replaceHeader(open, entry, true);
    const head = document.querySelector(`#reading-pane .pane-card[data-pid="${pid}"] .pane-head`);
    if (head) head.innerHTML = this._headHtml(entry, `pane-title-${pid}`);
  },

  /** Swap a list result's header between closed and open, keeping the focus. */
  _replaceHeader(header, entry, open) {
    const focused = typeof header.contains === 'function' && header.contains(document.activeElement);
    const card = header.parentNode;
    header.outerHTML = this._cardHeaderHtml(entry, open);
    const fresh = card && card.querySelector ? card.querySelector(':scope > .card-header') : null;
    if (fresh && focused) {
      this._setListStop(fresh);
      fresh.focus({ preventScroll: true });
    }
    return fresh;
  },

  /**
   * The head line names an open claim a page carries, and the claims live in
   * reconciliation.json. A result list loads it once the list stands, in idle
   * time, and rewrites the lines already on screen when it arrives.
   */
  _scheduleReconciliation() {
    if (typeof Edit === 'undefined' || Edit.reconciliation !== null || this._reconScheduled) return;
    this._reconScheduled = true;
    const load = () => this._ensureReconciliation().then(() => {
      for (const card of document.querySelectorAll('#results-list .entry-card')) {
        this.refreshCardMeta(parseInt(card.dataset.pid, 10));
      }
    });
    if (typeof requestIdleCallback === 'function') requestIdleCallback(load, { timeout: 4000 });
    else setTimeout(load, 1500);
  },

  /** How a source page names what it documents. */
  PAGE_KIND_LABELS: {
    'author-page': 'Author page',
    'edition-page': 'Edition page',
    'single-publication': 'Single publication',
  },

  _publicationCountLabel(e) {
    const n = Number(e.publicationCount);
    if (!Number.isFinite(n) || n < 0) return '';
    const noun = e.pageKind === 'edition-page' ? 'edition' : 'publication';
    return `${n} ${noun}${n === 1 ? '' : 's'}`;
  },

  _pageKindLine(e) {
    const kind = this.PAGE_KIND_LABELS[e.pageKind];
    const count = this._publicationCountLabel(e);
    if (!kind) return count;
    return count ? `${kind}, ${count}` : kind;
  },

  /**
   * Open or close a list result in place. The open card's header is its
   * head; the closed one is the line that opens it again. A permalink has no
   * closed form, and a list result closes through its Close button or Escape.
   */
  _setCardExpanded(cardEl, on) {
    cardEl.classList.toggle('card-expanded', on);
    const pid = parseInt(cardEl.dataset.pid, 10);
    const entry = this.entryMap.get(pid);
    const header = cardEl.querySelector('.card-header');
    if (header && entry && header.classList.contains('card-header-open') !== on) {
      this._replaceHeader(header, entry, on);
    }
    const nav = cardEl.querySelector('.card-nav');
    if (!nav) return;
    const [prev, next] = on ? this._cardNeighbours(pid) : [null, null];
    const closable = on && !this.state.singleEntry;
    nav.hidden = prev == null && next == null && !closable;
    const prevBtn = nav.querySelector('[data-act="card-prev"]');
    const nextBtn = nav.querySelector('[data-act="card-next"]');
    const closeBtn = nav.querySelector('[data-act="card-close"]');
    if (prevBtn) prevBtn.hidden = prev == null;
    if (nextBtn) nextBtn.hidden = next == null;
    if (closeBtn) closeBtn.hidden = !closable;
  },

  /**
   * The entries left and right of a card. In a list that is the rendered
   * order; on the `#entry=` permalink it is the list the session last
   * rendered, and without such a list the card has no neighbours.
   */
  _cardNeighbours(pageId) {
    const ids = this.state.singleEntry
      ? (this._listIds || [])
      : [...document.querySelectorAll('#results-list .entry-card')]
        .map(card => parseInt(card.dataset.pid, 10));
    const at = ids.indexOf(pageId);
    if (at === -1) return [null, null];
    return [at > 0 ? ids[at - 1] : null, at < ids.length - 1 ? ids[at + 1] : null];
  },

  /** Open the neighbouring entry, in the list or as its own permalink. */
  goToNeighbour(pageId, dir) {
    const [prev, next] = this._cardNeighbours(pageId);
    const target = dir > 0 ? next : prev;
    if (target == null) return;
    if (this.state.singleEntry) {
      if (typeof Records !== 'undefined') Records.saveSnapshot();
      this.goTo(`entry=${target}`);
      return;
    }
    // toggleCard closes whatever is open and scrolls the new card into view.
    this.toggleCard(target);
    const header = document.querySelector(`#card-${target} .card-header`);
    if (header) header.focus();
  },

  /** Open a card in the list unless it is open already. */
  openCard(pageId) {
    const header = this._listHeader(pageId);
    const card = header && header.closest('.entry-card');
    if (card && !card.classList.contains('card-expanded')) this.toggleCard(pageId);
  },

  toggleCard(pageId) {
    // Beside the pane nothing opens in the list; the pane shows the choice.
    if (this._paneMode) {
      this.selectEntry(pageId);
      return;
    }
    const detailEl = document.getElementById(`card-detail-${pageId}`);
    const cardEl = document.getElementById(`card-${pageId}`);
    if (!detailEl || !cardEl) return;

    // If already open, close it
    if (!detailEl.classList.contains('hidden')) {
      detailEl.classList.add('hidden');
      this._setCardExpanded(cardEl, false);
      return;
    }

    // Close any other open card
    document.querySelectorAll('#results-list .card-detail:not(.hidden)').forEach(el => {
      el.classList.add('hidden');
      this._setCardExpanded(el.closest('.entry-card'), false);
    });

    // Render detail content and expand
    const entry = this.entryMap.get(pageId);
    if (entry) {
      detailEl.innerHTML = Detail.renderInline(entry);
      detailEl.classList.remove('hidden');
      this._setCardExpanded(cardEl, true);
      // Scroll card into view if needed
      // An explicit 'smooth' overrides the CSS reduced-motion rule, so the
      // preference is read here as well.
      cardEl.scrollIntoView({ behavior: PREFERS_REDUCED_MOTION ? 'auto' : 'smooth', block: 'nearest' });
      // The expanded card is the first place reconciliation data shows up, so
      // this is where it is fetched rather than on every page load.
      if (Edit.reconciliation === null) {
        this._ensureReconciliation().then(() => Edit._rerender(pageId));
      }
    }
  },

  /** Close an open list result and return the focus to its line. */
  _closeCard(cardEl) {
    this.toggleCard(parseInt(cardEl.dataset.pid, 10));
    const header = cardEl.querySelector('.card-header');
    if (header) {
      this._setListStop(header);
      header.focus();
    }
  },

  /**
   * Load the additive curation data once, sharing one promise across the
   * places that need it (an expanded card, the edit toggle). Curate.render
   * holds its own await on the same idempotent loader.
   */
  _ensureReconciliation() {
    if (!this._reconPromise) this._reconPromise = Edit.loadReconciliation();
    return this._reconPromise;
  },

  /**
   * Human-readable value of one filter. Chips and the result label resolve
   * their labels here, so a period reads as its own name in both instead of
   * as the raw key in one of them.
   */
  _filterDisplay(key, val) {
    if (Array.isArray(val)) return val.map(value => this._filterDisplay(key, value)).join(' or ');
    if (key === 'type') return this.typeLabel(val);
    if (key === 'layer') return this.LAYER_LABELS[val] || val;
    if (key === 'period') return PERIOD_LABELS[val] || val;
    if (key === 'review') return this.reviewLabel(val);
    if (key === 'decade') return `${val}s`;
    if (key === 'years') return String(val).replace('-', '–');
    return String(val);
  },

  /** Active filters plus the query, in a stable order. */
  _activeFilters() {
    const active = [];
    for (const key of this.FILTER_KEYS) {
      const val = this.state.filters[key];
      if (val == null || val === '') continue;
      // A decade wins over a stale range, matching yearBounds.
      if (key === 'years' && this.state.filters.decade) continue;
      active.push({
        key,
        label: this.FILTER_LABELS[key] || key,
        display: this._filterDisplay(key, val),
      });
    }
    if (this.state.query) {
      active.push({ key: 'search', label: 'Search', display: this.state.query });
    }
    // The print filters of a list that shows print records, from Records.
    if (typeof Records !== 'undefined') active.push(...Records.chips());
    return active;
  },

  renderChips() {
    const container = document.getElementById('filter-chips');
    if (!container) return;
    const active = this._activeFilters();
    const chips = active.map(({ key, label, display }) =>
      `<span class="chip" data-filter-key="${esc(key)}">${esc(label)}: ${esc(display)}
        <button aria-label="Remove filter ${esc(label)}: ${esc(display)}">&times;</button></span>`);
    if (active.length > 1) {
      chips.push('<button class="chip-clear" data-filter-key="all">Clear all</button>');
    }
    container.innerHTML = chips.join('');
  },

  /**
   * The heading of the result view: what was asked for and how much answered.
   * A query yields results, a filter set yields entries, and the unfiltered
   * list says so instead of counting a selection nobody made. The print
   * filters describe the print records, which Records counts itself.
   */
  _resultsLabel(total) {
    // The permalink names itself. Written here rather than after the render,
    // because every rerender of that route (edit mode, sort) went through the
    // count label and relabelled the record as a filtered list of one.
    if (this.state.singleEntry) return 'Permalink — 1 entry';
    const n = total.toLocaleString('en');
    const printKeys = typeof Records !== 'undefined' ? Records.CHIP_KEYS : {};
    const facets = this._activeFilters()
      .filter(({ key }) => key !== 'search' && !printKeys[key]).map(({ display }) => display);
    let label;
    if (this.state.query) {
      label = `${n} result${total !== 1 ? 's' : ''} for \u201c${this.state.query}\u201d`;
      if (facets.length) label += `: ${facets.join(', ')}`;
    } else if (facets.length) {
      label = `${n} ${total === 1 ? 'entry' : 'entries'}: ${facets.join(', ')}`;
    } else {
      label = `All ${n} ${total === 1 ? 'entry' : 'entries'}`;
    }
    // A capped search used to look like a complete count.
    if (this._searchCapped) {
      label += ` (first ${this.SEARCH_LIMIT.toLocaleString('en')} matches)`;
    }
    return label;
  },

  setFilter(key, value) {
    if (this._overview) {
      location.hash = this._recordsHash(new URLSearchParams({ [key]: value }));
      return;
    }
    this.state.filters[key] = value;
    this.applyFilters({ push: true });
    this.showView('results');
  },

  removeFilter(key) {
    // A print filter belongs to Records and leaves the list a list.
    if (typeof Records !== 'undefined' && Records.clearKey(key)) {
      this.state.records = true;
      this.applyFilters({ push: true });
      return;
    }
    delete this.state.filters[key];
    if (!this.state.query && Object.keys(this.state.filters).length === 0 && !this._keepsList()) {
      location.hash = '';
    } else {
      this.applyFilters({ push: true });
    }
  },

  clearSearch() {
    this.state.query = '';
    const input = document.getElementById('search-input');
    if (input) input.value = '';
    if (Object.keys(this.state.filters).length === 0 && !this._keepsList()) {
      location.hash = '';
    } else {
      this.applyFilters({ push: true });
    }
  },

  /** A list with print records stays a list when its last wiki filter goes. */
  _keepsList() {
    return typeof Records !== 'undefined' && Records.state.source !== 'wiki';
  },

  /** Drop query and every filter at once, from the chip bar or the empty state. */
  clearAll() {
    this._resetSearchState();
    location.hash = '';
  },

  // Session-scoped result list from the data-quality workbench: shows a
  // precomputed entry set under its own label. Not hash-addressable — the
  // lists derive from artifacts, not from filter state.
  showCustomResults(entries, label) {
    this._resetSearchState();
    this.state.records = false;
    // The list can be opened while a permalink is on screen, and it is a list.
    this.state.singleEntry = false;
    this.state.publicationId = null;
    this.state.customLabel = label;
    this.filtered = [...entries];
    this.state.page = 0;
    this.state.selectedId = null;
    this.sortEntries();
    // The list carries no hash, so the way back has to be on the page.
    this._setResultsContext(this._backLinkHtml());
    this.showView('results');
    this.renderResults();
    Facets.render(this.filtered);
    this.renderChips();
    document.getElementById('results-count').textContent =
      `${label} — ${entries.length.toLocaleString('en')} entr${entries.length === 1 ? 'y' : 'ies'}`;
  },

  /** Routes a session list can be opened from, with the name of the way back. */
  RESULT_ORIGINS: { 'data/quality': 'Data Quality', stats: 'Explore' },

  _backLinkHtml() {
    const from = location.hash.slice(1);
    // The workbench route carries a segment of its own; Explore keys on its slug.
    const name = this.RESULT_ORIGINS[from] || this.RESULT_ORIGINS[from.split('/')[0]];
    if (!name) return '';
    return `<button class="link-btn results-back" data-act="back" data-hash="${esc(from)}">
      &larr; Back to ${esc(name)}</button>`;
  },

  _setResultsContext(html) {
    const el = document.getElementById('results-context');
    if (!el) return;
    el.innerHTML = html;
    el.classList.toggle('hidden', !html);
  },

  /**
   * Navigate to a hash that may already be the current one. A session list
   * leaves the hash of the view it was opened from untouched, so assigning it
   * again fires no hashchange and the guard would swallow the route.
   */
  goTo(hash) {
    if (location.hash.slice(1) === hash) {
      this._lastHash = null;
      this.handleRoute();
    } else {
      location.hash = hash;
    }
  },

  // --- Mobile filter drawer ---
  /**
   * Move the sidebar into the drawer instead of copying its markup. The copy
   * duplicated every element id, froze at the state of the moment it was
   * taken, and its facet clicks reached the original list, so the drawer never
   * reflected or closed on a selection.
   */
  openMobileFacets() {
    const overlay = document.getElementById('mobile-facets');
    const host = document.getElementById('mobile-facet-content');
    const sidebar = document.getElementById('facets');
    if (!overlay || !host || !sidebar || !overlay.classList.contains('hidden')) return;
    this._facetHome = sidebar.parentNode;
    this._facetAnchor = sidebar.nextSibling;
    host.appendChild(sidebar);
    overlay.classList.remove('hidden');
    this._mobileOpener = document.activeElement;
    const close = document.getElementById('mobile-filter-close');
    if (close) close.focus();
  },

  /**
   * Put the sidebar back and hide the drawer. A widening window closes the
   * drawer as well, because the opener is gone at desktop width and the
   * sidebar would otherwise stay inside a hidden overlay; the focus then
   * stays on the facet control it was on rather than jumping to that opener.
   */
  closeMobileFacets(opts) {
    const overlay = document.getElementById('mobile-facets');
    if (!overlay || overlay.classList.contains('hidden')) return;
    const active = document.activeElement;
    overlay.classList.add('hidden');
    const sidebar = document.getElementById('facets');
    if (sidebar && this._facetHome) {
      this._facetHome.insertBefore(sidebar, this._facetAnchor);
    }
    this._facetHome = null;
    this._facetAnchor = null;
    const keepInSidebar = opts && opts.keepFocus && sidebar && active && sidebar.contains(active);
    if (keepInSidebar) {
      active.focus();
    } else if (this._mobileOpener && typeof this._mobileOpener.focus === 'function') {
      this._mobileOpener.focus();
    }
    this._mobileOpener = null;
  },

  /** Width up to which the sidebar lives in the drawer (styles.css). */
  DRAWER_QUERY: '(max-width: 1024px)',

  _watchDrawerWidth() {
    if (typeof window.matchMedia !== 'function') return;
    const query = window.matchMedia(this.DRAWER_QUERY);
    const onChange = (ev) => {
      if (!ev.matches) this.closeMobileFacets({ keepFocus: true });
    };
    if (query.addEventListener) query.addEventListener('change', onChange);
    else if (query.addListener) query.addListener(onChange);
  },

  /** Escape closes the drawer; Tab stays inside it while it is open. */
  _mobileFacetsKeydown(ev) {
    if (ev.key === 'Escape') {
      ev.preventDefault();
      this.closeMobileFacets();
      return;
    }
    if (ev.key !== 'Tab') return;
    const panel = document.querySelector('#mobile-facets .mobile-panel');
    if (!panel) return;
    const focusable = [...panel.querySelectorAll(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'
    )].filter(el => el.offsetParent !== null || el === document.activeElement);
    if (!focusable.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (ev.shiftKey && document.activeElement === first) {
      ev.preventDefault();
      last.focus();
    } else if (!ev.shiftKey && document.activeElement === last) {
      ev.preventDefault();
      first.focus();
    }
  },

  /**
   * Move the keyboard focus from card header to card header. Reading a list
   * is walking it, so the walk moves the focus and leaves opening to Enter.
   */
  _focusCard(dir) {
    const headers = [...document.querySelectorAll('#results-list .card-header')];
    if (!headers.length) return;
    const active = document.activeElement;
    const current = (active && active.closest
      ? active.closest('#results-list .card-header') : null)
      // Beside the pane the walk goes on from the selection, wherever the
      // focus is, so j in the card steps to the next result, not the first.
      || (this._paneMode ? this._listHeader(this.state.selectedId) : null);
    const at = headers.indexOf(current);
    const next = at === -1 ? (dir > 0 ? 0 : headers.length - 1) : at + dir;
    if (next < 0 || next >= headers.length) return;
    this._setListStop(headers[next]);
    headers[next].focus({ preventScroll: true });
    headers[next].scrollIntoView({ block: 'nearest' });
    // Beside the pane, walking the list is choosing in it.
    if (this._paneMode) {
      this.selectEntry(parseInt(headers[next].closest('.entry-card').dataset.pid, 10));
    }
  },

  /** Slash lands in whichever search field the current view shows. */
  focusSearch() {
    const wrap = document.querySelector('.header-search');
    if (wrap && !wrap.classList.contains('hidden')) {
      this._focusHeaderSearch();
      return;
    }
    const home = document.getElementById('home-search-input');
    if (home) home.focus();
  },

  // Edit-mode keyboard: j/k walks the result cards (next/previous expanded).
  _stepCard(dir) {
    const cards = [...document.querySelectorAll('#results-list .entry-card')];
    if (!cards.length) return;
    const openIdx = cards.findIndex(c => c.classList.contains('card-expanded'));
    const next = openIdx === -1 ? (dir > 0 ? 0 : cards.length - 1) : openIdx + dir;
    if (next < 0 || next >= cards.length) return;
    this.toggleCard(parseInt(cards[next].dataset.pid));
  },

  // --- Search input ---
  /**
   * The one search behaviour. The header field and the start-page field feed
   * the same debounce, so the two places do not teach two different models of
   * when a search happens.
   */
  onSearchInput(value) {
    clearTimeout(this._searchTimer);
    this._searchTimer = setTimeout(() => this.commitSearch(value), 200);
  },

  commitSearch(value) {
    clearTimeout(this._searchTimer);
    const raw = String(value == null ? '' : value).trim();
    if (this._overview) {
      if (raw.length < this.MIN_QUERY_LENGTH || this._loadingRecords) return;
      const status = document.getElementById('search-status');
      status.textContent = 'Loading records for your search…';
      status.classList.remove('hidden');
      return this.init(true);
    }
    // A single character matches almost the whole corpus; it is not yet a query.
    this.state.query = raw.length >= this.MIN_QUERY_LENGTH ? raw : '';
    if (this.state.query || Object.keys(this.state.filters).length > 0) {
      const fromHome = this.state.view !== 'results';
      this.applyFilters({ push: true });
      // The search field keeps the focus; announcing the view would take it
      // away mid-word.
      this.showView('results', { focus: false });
      // The start-page field does not exist on the results view, so typing
      // continues in the header field, caret at the end.
      if (fromHome) this._focusHeaderSearch();
    } else {
      location.hash = '';
    }
  },

  _focusHeaderSearch() {
    const input = document.getElementById('search-input');
    if (!input) return;
    input.value = this.state.query;
    input.focus();
    try {
      input.setSelectionRange(input.value.length, input.value.length);
    } catch (e) { /* not a field that carries a selection */ }
  },

  // --- Events ---
  bindEvents() {
    const searchInput = document.getElementById('search-input');
    searchInput.addEventListener('input', (ev) => {
      this.onSearchInput(ev.target.value);
    });

    // Escape keeps the query and the field. The native clear of a search
    // input fires `input` with an empty value, which committed an empty query
    // and threw the reader from their result list back to the start view;
    // blurring instead left the keyboard focus on the body.
    searchInput.addEventListener('keydown', (ev) => {
      if (ev.key !== 'Escape' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
      ev.preventDefault();
      ev.target.value = this.state.query;
    });

    document.getElementById('sort-select').addEventListener('change', (ev) => {
      this.state.sort = ev.target.value;
      this.state.selectedId = null;
      this.sortEntries();
      this.renderResults();
      // Only a hash-addressable result list may write itself back to the URL;
      // the workbench lists derive from artifacts and carry no hash.
      if (this.isAddressableResults()) this.updateURL(true);
    });

    // Delegated click/keydown on results list (replaces per-card inline handlers)
    const resultsList = document.getElementById('results-list');
    resultsList.addEventListener('click', (ev) => {
      const action = ev.target.closest('[data-act]');
      if (action && action.dataset.act === 'clear-all') {
        this.clearAll();
        return;
      }
      if (action && (action.dataset.act === 'card-prev' || action.dataset.act === 'card-next')) {
        const card = action.closest('.entry-card');
        if (card) {
          this.goToNeighbour(parseInt(card.dataset.pid, 10),
            action.dataset.act === 'card-next' ? 1 : -1);
        }
        return;
      }
      if (action && action.dataset.act === 'card-close') {
        const card = action.closest('.entry-card');
        if (card) this._closeCard(card);
        return;
      }
      // Only a closed result's header opens; an open head holds its own controls.
      const header = ev.target.closest('.card-header[role="button"]');
      if (header) {
        const card = header.closest('.entry-card');
        if (card) this.toggleCard(parseInt(card.dataset.pid));
      }
    });

    const readingPane = document.getElementById('reading-pane');
    if (readingPane) {
      readingPane.addEventListener('click', (ev) => {
        const action = ev.target.closest('[data-act="card-prev"], [data-act="card-next"]');
        if (!action) return;
        const card = action.closest('.pane-card');
        if (card) {
          this.goToNeighbour(parseInt(card.dataset.pid, 10),
            action.dataset.act === 'card-next' ? 1 : -1);
        }
      });
    }

    // Way back out of a session list, and the retry of the Explore libraries.
    document.addEventListener('click', (ev) => {
      const el = ev.target.closest('#results-context [data-act="back"], [data-act="retry-explore"]');
      if (!el) return;
      if (el.dataset.act === 'back') this.goTo(el.dataset.hash);
      else { this._lastHash = null; this.handleRoute(); }
    });
    // Clicking a header makes it the tab stop, so Tab continues from where the
    // reader is rather than from the top of the list.
    resultsList.addEventListener('focusin', (ev) => {
      const header = ev.target.closest && ev.target.closest('.card-header');
      if (header) this._setListStop(header);
    });

    resultsList.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter' || ev.key === ' ') {
        // The key on the header itself; Enter on a link inside an open head
        // follows the link.
        const header = ev.target.closest('.card-header[role="button"]');
        if (header && header === ev.target) {
          ev.preventDefault();
          const card = header.closest('.entry-card');
          if (card) this.toggleCard(parseInt(card.dataset.pid));
        }
      }
    });

    // Delegated click on filter chips
    document.getElementById('filter-chips').addEventListener('click', (ev) => {
      const btn = ev.target.closest('button');
      if (!btn) return;
      if (btn.dataset.filterKey === 'all') { this.clearAll(); return; }
      const chip = btn.closest('.chip');
      if (!chip) return;
      const key = chip.dataset.filterKey;
      if (key === 'search') this.clearSearch();
      else this.removeFilter(key);
    });

    // Batch export button
    document.getElementById('batch-export-btn').addEventListener('click', () => {
      const total = this.filtered.length;
      // A very large export takes a while and produces a file few people meant
      // to ask for, so it is confirmed rather than started silently.
      if (total > this.BATCH_CONFIRM_ABOVE && typeof confirm === 'function'
          && !confirm(`${this._batchExportLabel()}?`)) {
        return;
      }
      // The export loads a publication file per page, so the button says that
      // it is working and afterwards how many citations it wrote.
      Export.batchBibtex(this.filtered, (state) => this._batchExportState(state));
    });

    document.getElementById('load-more-btn').addEventListener('click', () => {
      this.state.page++;
      const start = this.state.page * this.state.pageSize;
      const end = Math.min(start + this.state.pageSize, this.filtered.length);
      const visible = this.filtered.slice(start, end);
      document.getElementById('results-list')
        .insertAdjacentHTML('beforeend', visible.map(e => this.renderCard(e)).join(''));
      document.getElementById('load-more').classList.toggle('hidden', end >= this.filtered.length);
    });

    document.getElementById('home-link').addEventListener('click', (ev) => {
      ev.preventDefault();
      location.hash = '';
    });

    // Mobile filter
    document.getElementById('mobile-filter-btn')
      .addEventListener('click', () => this.openMobileFacets());
    document.getElementById('mobile-filter-close')
      .addEventListener('click', () => this.closeMobileFacets());
    const overlay = document.getElementById('mobile-facets');
    overlay.addEventListener('click', (ev) => {
      if (ev.target === overlay) this.closeMobileFacets();
    });
    overlay.addEventListener('keydown', (ev) => this._mobileFacetsKeydown(ev));
    this._watchDrawerWidth();
    this._watchPaneWidth();

    // Keyboard on the result view: slash reaches the search field, j/k and the
    // arrows walk the card headers, Escape closes the open card. In edit mode
    // j/k keep stepping from expanded card to expanded card, which is the
    // adjudication walk the triage sort exists for.
    document.addEventListener('keydown', (ev) => {
      // A browser or OS shortcut is not a card command.
      if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
      const t = ev.target;
      const inField = !!t && (t.isContentEditable
        || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName));
      if (ev.key === '/' && !inField) {
        ev.preventDefault();
        this.focusSearch();
        return;
      }
      if (this.state.view !== 'results' || inField) return;
      // The drawer runs its own key handling while it is open.
      const overlay = document.getElementById('mobile-facets');
      if (overlay && !overlay.classList.contains('hidden')) return;
      // Arrows stay the page scroll everywhere but inside the walk itself.
      const onCard = !!(t && t.closest && t.closest('#results-list .card-header'));
      if (onCard && (ev.key === 'ArrowDown' || ev.key === 'ArrowUp')) {
        ev.preventDefault();
        this._focusCard(ev.key === 'ArrowDown' ? 1 : -1);
        return;
      }
      if (ev.key === 'j' || ev.key === 'k') {
        ev.preventDefault();
        const dir = ev.key === 'j' ? 1 : -1;
        // Beside the pane the walk already opens each card it reaches.
        if (this.state.editMode && !this._paneMode) this._stepCard(dir);
        else this._focusCard(dir);
        return;
      }
      if (ev.key === 'Escape') {
        // The note on the values closes like any other disclosure that
        // floats over the list, with the focus kept on its control.
        const info = t && t.closest && t.closest('.results-info[open]');
        if (info) {
          ev.preventDefault();
          info.open = false;
          const summary = info.querySelector('summary');
          if (summary) summary.focus();
          return;
        }
        // In the pane, Escape leads back to the result it shows.
        if (this._paneMode) {
          const inPane = t && t.closest && t.closest('#reading-pane');
          const header = this._listHeader(this.state.selectedId);
          if (inPane && header) {
            ev.preventDefault();
            header.focus();
          }
          return;
        }
        // A permalink is the record itself and has nothing to close.
        if (this.state.singleEntry) return;
        const open = document.querySelector('#results-list .entry-card.card-expanded');
        if (!open) return;
        ev.preventDefault();
        this._closeCard(open);
      }
    });

    // Edit mode toggle (localhost only). It is a destination of the header
    // like the four pages, so it sits in the navigation as its last item.
    if (this.state.isLocal) {
      const nav = document.querySelector('.site-nav');
      const toggle = document.createElement('button');
      toggle.id = 'edit-toggle';
      toggle.className = 'nav-item-btn';
      toggle.title = 'Curation mode (available on localhost only): review fields against the source, decide authority candidates, export decisions as a patch file';
      toggle.textContent = 'Edit';
      toggle.addEventListener('click', () => this.toggleEditMode());
      nav.appendChild(toggle);
      this._updateEditToggleVisibility();
    }
  },

  // --- Help dialog ---
  // The header's "?" opens it; #help and #about/help open it over the
  // Documentation page. Escape is the native cancel of a modal dialog.
  _bindHelp() {
    const btn = document.getElementById('help-btn');
    const dialog = document.getElementById('help-dialog');
    if (!btn || !dialog || this._helpBound) return;
    this._helpBound = true;
    btn.addEventListener('click', () => this.openHelp());
    // A text selection that starts in the box and ends over the backdrop also
    // clicks the dialog element, so the press has to start there as well.
    let pressedOnBackdrop = false;
    dialog.addEventListener('pointerdown', (ev) => { pressedOnBackdrop = ev.target === dialog; });
    dialog.addEventListener('click', (ev) => {
      // The dialog box has no padding of its own, so a click on the dialog
      // element itself is a click on the backdrop.
      const onBackdrop = ev.target === dialog && pressedOnBackdrop;
      pressedOnBackdrop = false;
      if (onBackdrop || ev.target.closest('[data-help-close]')) {
        dialog.close();
        return;
      }
      const link = ev.target.closest('a[href^="#"]');
      if (link) {
        // The link leads to a view that takes the focus itself.
        this._helpLeaving = true;
        dialog.close();
        // A link to the address already shown fires no hashchange; route it
        // here so it still scrolls to its section and focuses it.
        if (link.hash === location.hash) {
          this._lastHash = null;
          this.handleRoute();
        }
      }
    });
    dialog.addEventListener('close', () => {
      if (!this._helpLeaving) btn.focus();
      this._helpLeaving = false;
    });
  },

  openHelp() {
    const dialog = document.getElementById('help-dialog');
    if (!dialog || dialog.open) return;
    const body = document.getElementById('help-dialog-body');
    if (body && !body.childElementCount) body.innerHTML = Pages.help();
    dialog.showModal();
  },

  toggleEditMode() {
    // The curation mode is a localhost tool; the published site must not
    // enter it even when the setter is called from the console.
    if (!this.state.isLocal) return;
    this.state.editMode = !this.state.editMode;
    document.body.classList.toggle('edit-mode', this.state.editMode);
    const btn = document.getElementById('edit-toggle');
    if (btn) {
      btn.classList.toggle('active', this.state.editMode);
      btn.textContent = this.state.editMode ? 'Editing' : 'Edit';
    }
    this._setTriageSortOption(this.state.editMode);
    if (this.state.editMode) {
      const note = document.getElementById('edit-pending-note');
      if (note) note.remove();   // the counter is actionable again
      // Triage hints need the artifact; refresh once it is in (cards render
      // their hint chips only from a full pass, so redraw the results list).
      Promise.all([Edit.loadTriage(), this._ensureReconciliation()])
        .then(() => this._refreshAfterEditToggle());
    } else {
      this._refreshAfterEditToggle();
    }
  },

  // The "needs review" sort exists only while edit mode is on.
  _setTriageSortOption(on) {
    const sel = document.getElementById('sort-select');
    if (!sel) return;
    let opt = sel.querySelector('option[value="triage"]');
    if (on && !opt) {
      opt = document.createElement('option');
      opt.value = 'triage';
      opt.textContent = 'Needs review first';
      sel.appendChild(opt);
    } else if (!on && opt) {
      if (this.state.sort === 'triage') {
        this.state.sort = 'relevance';
        sel.value = 'relevance';
        this.sortEntries();
        if (this.isAddressableResults()) this.updateURL(false);
      }
      opt.remove();
    }
  },

  // Redraw the results list after an edit-mode change, keeping the
  // expanded card open.
  _refreshAfterEditToggle() {
    if (this.state.view !== 'results') return;
    // Beside the pane the selection survives the render by itself.
    const expanded = document.querySelector('#results-list .entry-card.card-expanded');
    const expandedPid = expanded ? parseInt(expanded.dataset.pid, 10) : null;
    if (this.state.sort === 'triage') this.sortEntries();
    this.renderResults();
    if (expandedPid != null && this.entryMap.has(expandedPid)) this.openCard(expandedPid);
  },
};

// Boot (constants, utils, export loaded via separate script tags)
document.addEventListener('DOMContentLoaded', () => App.start());
