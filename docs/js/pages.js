/**
 * Static content — the Documentation page (project and citation, method,
 * data) and the body of the help dialog. Each method returns an HTML string;
 * the page is rendered into #view-page, the help into #help-dialog-body.
 *
 * Counts come from App.data._meta so the prose cannot drift away from the
 * shipped dataset. The document title is set by App._updateTitle alone.
 */
const Pages = {

  render(slug) {
    const container = document.getElementById('view-page');
    const renderer = this[slug];
    if (!renderer) return;
    container.innerHTML = renderer.call(this);
    // The playground fills its markup before the router scrolls to a
    // section, so an address below it lands on a page of its final height.
    if (slug === 'docs') JsonldPlayground.init();
    window.scrollTo(0, 0);
  },

  /** Whether #view-page currently holds the page of this slug. */
  isShown(slug) {
    const container = document.getElementById('view-page');
    return !!(container && container.querySelector(`[data-page="${slug}"]`));
  },

  // --- Shared helpers ---------------------------------------------------

  _meta() {
    return (App.data && App.data._meta) || {};
  },

  _num(value) {
    return typeof value === 'number' ? value.toLocaleString('en') : '—';
  },

  /** Coverage percentage of a field, from the shipped baseline. */
  _cov(field) {
    const cov = this._meta().fieldCoverage || {};
    return cov[field] ? `${cov[field].pct}%` : '—';
  },

  _typeCount() {
    const types = this._meta().entryTypes;
    return types ? Object.keys(types).length : Object.keys(ENTRY_TYPE_LABELS).length;
  },

  _yearRange() {
    const r = this._meta().yearRange;
    return r ? `${r.min}–${r.max}` : '';
  },

  /** Pages published from a restored earlier revision instead of the latest. */
  _restoredRevisionCount() {
    const entries = (App.data && App.data.entries) || [];
    return entries.filter(entry => entry.sourceRevision).length;
  },

  // Said once, in the section on statement states, so the page cannot say
  // two different things about who decided the authority links.
  AUTHORITY_DECISION_NOTE: 'Place and work authority links were decided by LLM agents under '
    + 'delegation by the operator and are revisable; no human review of them has been released yet.',

  /**
   * The parts of the Documentation page and their sections. A section is
   * addressed as #docs/<id> and rendered as #sec-<id>; App.LEGACY_ROUTES maps
   * the addresses of the former About and Data pages onto these ids.
   */
  DOCS_PARTS: [
    { id: 'project', label: 'Project and citation', sections: [
      ['origin', 'Origin'],
      ['imprint', 'Imprint'],
      ['citation', 'How to cite'],
      ['licence', 'Licence and contact'],
    ] },
    { id: 'method', label: 'Method', sections: [
      ['pipeline', 'From the wiki to the dataset'],
      ['model', 'The data model'],
      ['states', 'Statement states and provenance'],
      ['limitations', 'Known limitations'],
    ] },
    { id: 'data', label: 'Data', sections: [
      ['downloads', 'Downloads'],
      ['spec', 'Specification and vocabulary'],
      ['playground', 'JSON-LD playground'],
      ['quality', 'Data quality'],
    ] },
  ],

  /**
   * The section navigation: a list of the parts with their sections, in three
   * columns and in one on a narrow screen. A list of links, unlike a select,
   * claims no current position and works for the section already shown.
   */
  _docsNav() {
    const parts = this.DOCS_PARTS.map(part => `<li>
        <a class="docs-toc-part" href="#docs/${part.id}">${esc(part.label)}</a>
        <ul>${part.sections.map(([id, label]) =>
          `<li><a href="#docs/${id}">${esc(label)}</a></li>`).join('')}</ul>
      </li>`).join('');
    return `<nav class="docs-nav" aria-label="Documentation sections">
        <ul class="docs-toc">${parts}</ul>
      </nav>`;
  },

  // ---------------------------------------------------------------------------
  // Documentation — project and citation, method, data in one page
  // ---------------------------------------------------------------------------
  docs() {
    const m = this._meta();
    const entries = this._num(m.ns0Count);
    const gh = 'https://github.com/chpollin/klawiter-rescue/blob/main';
    return `<div class="page-content page-content-wide docs-page" data-page="docs">
      <h1>Documentation</h1>
      ${this._docsNav()}

      <section id="sec-project" class="docs-part" aria-labelledby="docs-h-project">
        <h2 id="docs-h-project">Project and citation</h2>

        <section id="sec-origin">
          <h3>Origin</h3>
          <p>
            The Stefan Zweig Bibliography compiled by Randolph J. Klawiter is one of the most comprehensive reference
            works on Stefan Zweig (1881&ndash;1942). It holds ${entries}
            bibliographic records of publications by and about the Austrian author,
            covering fiction, essays, poetry, drama, correspondence, secondary
            literature, translations and collected editions in
            ${this._num(m.languageCount)} languages
            (${this._yearRange()}).
          </p>
          <p>
            It was compiled over several decades and published online as a
            MediaWiki instance. That wiki held
            6,725 pages: the bibliography entries republished here, redirect
            pages for cross-references and title variants, and a few hundred
            category descriptions. The redirects survive as a map of
            ${this._num(m.redirectCount)} alternative titles that lead a search or a
            cross-reference to its entry.
          </p>
          <p>
            When the hosting infrastructure was discontinued, the wiki went
            offline. An SQL database dump and eight binary content files survived
            as the sole remaining record in digital form. This site is the result
            of the rescue: the raw files were parsed, cleaned and transformed into
            a structured dataset that is both readable and machine-processable.
            How that was done is described under
            <a href="#docs/method">Method</a>; the published files and
            the vocabulary are documented under <a href="#docs/data">Data</a>.
          </p>
          <p>
            The project is connected to
            <a href="https://stefanzweig.digital/" target="_blank" rel="noopener">Stefan Zweig Digital</a>,
            a research initiative at the Literaturarchiv Salzburg providing
            digital access to Zweig&rsquo;s literary estate. The bibliography
            complements that collection by documenting the publication history the
            estate materials produced, and the visual design follows the Stefan
            Zweig Digital design language to signal the affiliation.
          </p>
        </section>

        <section id="sec-imprint">
          <h3>Imprint</h3>
          <ul>
            <li>
              <strong>Bibliography</strong> &mdash; compiled by Dr. Randolph J.
              Klawiter (1930&ndash;2021), who was Professor Emeritus of German at
              the University of Notre Dame, Indiana, USA
            </li>
            <li>
              <strong>Literaturarchiv Salzburg</strong> &mdash; institutional
              context and connection to the
              <a href="https://stefanzweig.digital/" target="_blank" rel="noopener">Stefan Zweig Digital</a>
              research infrastructure
            </li>
            <li>
              <strong>Data rescue and publication</strong> &mdash; edited by
              Christopher Pollin (Digital Humanities Craft): data extraction
              pipeline, frontend development and publication
            </li>
            <li>
              <strong>Legal notice</strong> &mdash; provider of this website, in the
              <a href="https://dhcraft.org/imprint/" target="_blank" rel="noopener">imprint of Digital Humanities Craft</a>
            </li>
          </ul>
        </section>

        <section id="sec-citation">
          <h3>How to cite</h3>
          <p>
            When referencing this resource in academic publications, please use:
          </p>
          <blockquote>
            Klawiter, Randolph J.: <em>Stefan Zweig Bibliography.</em> Edited by
            Christopher Pollin (Digital Humanities Craft). Version 0.9, 2026.
            URL: <code>https://chpollin.github.io/klawiter-rescue/</code>
          </blockquote>
          <p>
            To cite a single entry, use its permalink
            (e.g. <code>https://chpollin.github.io/klawiter-rescue/#entry=3</code>).
          </p>
        </section>

        <section id="sec-licence">
          <h3>Licence and contact</h3>
          <p>
            The bibliographic dataset and the documentation are licensed under
            <a href="https://creativecommons.org/licenses/by/4.0/" target="_blank" rel="noopener">CC BY 4.0</a>,
            the source code of the extraction pipeline and this website under the
            MIT License. Source code, pipeline and documentation are in the
            <a href="https://github.com/chpollin/klawiter-rescue" target="_blank" rel="noopener">GitHub repository</a>;
            questions, corrections and collaboration inquiries go to its
            <a href="https://github.com/chpollin/klawiter-rescue/issues" target="_blank" rel="noopener">issue tracker</a>.
          </p>
        </section>
      </section>

      <section id="sec-method" class="docs-part" aria-labelledby="docs-h-method">
        <h2 id="docs-h-method">Method</h2>

        <section id="sec-pipeline">
          <h3>From the wiki to the dataset</h3>
          <p>
            The source material is a MediaWiki SQL database dump and eight binary
            content files holding the full content of the original wiki. The
            database stores content in a four-layer chain
            (page &rarr; revision &rarr; slot &rarr; content &rarr; text ID in a
            BLOB file); the pipeline resolves that chain per page and takes the
            latest revision. ${this._num(this._restoredRevisionCount())} pages use
            a restored earlier revision instead, because the wiki&rsquo;s automatic
            Redirect fixer overwrote the compiler&rsquo;s text after his last edit;
            the entry card of each names it under Source revision. The pipeline is
            written in Python and needs no database server.
          </p>
          <ol>
            <li>
              <strong>Extract</strong> &mdash; parse the SQL INSERT statements and
              the BLOB files directly and retrieve the latest text of every
              main-namespace page, or the restored revision named above.
            </li>
            <li>
              <strong>Fix encoding</strong> &mdash; detect and repair Mojibake
              (character corruption from Latin-1/UTF-8 misinterpretation), which
              brings the measured Mojibake rate to zero.
            </li>
            <li>
              <strong>Parse</strong> &mdash; extract title, year, publisher,
              location, language, translator, page count, categories,
              cross-references, reprints and table-of-contents items from the wiki
              markup with regular expressions.
            </li>
            <li>
              <strong>LLM enrichment</strong> &mdash; fill remaining gaps in
              publisher, location, translator and page count with
              <code>gemini-3.1-flash-lite-preview</code>, replayed from a frozen
              cache; the production run makes no network calls. Every derived
              value passes a Mojibake validation filter and is marked as
              model-derived in the provenance layer.
            </li>
            <li>
              <strong>Classify</strong> &mdash; assign each entry one of
              ${this._typeCount()} entry types from its wiki categories and one of
              five time periods from its publication year.
            </li>
            <li>
              <strong>Convert</strong> &mdash; emit the canonical JSON-LD graphs
              and the flat frontend projection this site loads.
            </li>
            <li>
              <strong>Validate</strong> &mdash; produce a quality report with
              field coverage, distributions and the entries carrying open signals.
            </li>
          </ol>
          <p>
            Quality assurance runs as an automated suite over encoding repair,
            regex patterns, markup parsing, classification and real-data
            extraction, plus SHACL contracts over both published graphs. A
            round-trip verification compares the final output against the original
            wiki text for every entry, a source census proves that every wiki page
            reaches the published data, and an LLM-as-a-judge evaluation assesses
            extraction quality on a stratified sample.
          </p>
        </section>

        <section id="sec-model">
          <h3>The data model</h3>
          <p>
            The dataset has two layers. The <strong>edition graph</strong> is the
            canonical publication: a work node carries its editions, an edition
            carries the publication facts of one concrete issue, and an annotation
            binds each asserted value to the source text slice it comes from.
            The <strong>flat entry layer</strong> is a declared projection of that
            graph, one record per wiki page, and it is what this site loads. The
            projection is lossy by design: where a wiki page describes several
            editions, the flat record cannot separate their fields. The edition
            graph separates them, but a separated edition is a deterministic
            proposal until a review confirms it against its source slice, and
            the entry card names each publication as a proposed or a confirmed
            edition wherever the record carries that state.
          </p>
        </section>

        <section id="sec-states">
          <h3>Statement states and provenance</h3>
          <p>
            Cases where the source text supports more than one reading are not
            silently resolved. A <strong>contested claim</strong> keeps the source
            value, the competing interpretations, the review history and the open
            status side by side, and it is exported as such. A candidate that has
            not been decided never becomes a confirmed authority link in the
            interface. Authority links connect place names to Wikidata and work
            titles to the work index of Stefan Zweig Digital.
            ${this.AUTHORITY_DECISION_NOTE} The entry card names the
            producer of each decision beside its state.
          </p>
          <p>
            Every asserted field carries its <strong>provenance</strong>: whether
            it was read from the markup by a regular expression, derived by the
            language model, or set by an editor. Reading by rule is the default,
            so the entry card marks only a value that is LLM-enriched or
            expert-curated, and the <a href="#data/quality">Data Quality</a> workbench
            lists the model-derived values as their own work queue.
          </p>
        </section>

        <section id="sec-limitations">
          <h3>Known limitations</h3>
          <p>
            Field coverage in the shipped dataset: year ${this._cov('year')},
            location ${this._cov('location')}, language ${this._cov('language')},
            page count ${this._cov('pageCount')}, publisher
            ${this._cov('publisher')}, translator ${this._cov('translator')}. In
            most cases the missing value is genuinely absent from the source text
            rather than missed by the extraction; shorter entries and journal
            articles often name no publisher, and German-language originals name
            no translator.
          </p>
          <ul>
            <li>
              One entry (page ID 2979, &ldquo;A unidade espiritual do
              mundo&rdquo;) could not be extracted because its text is present in
              none of the BLOB files.
            </li>
            <li>
              Some cross-references point to titles that no entry and no redirect
              carries. They remain unresolvable red links and are listed
              individually in the <a href="#data/quality">Data Quality</a> workbench.
            </li>
            <li>
              The flat entry layer cannot fully separate edition-specific fields
              on pages that describe several editions. The edition graph separates
              them as proposals, and an edition counts as confirmed only after a
              review against its source slice.
            </li>
          </ul>
        </section>
      </section>

      <section id="sec-data" class="docs-part" aria-labelledby="docs-h-data">
        <h2 id="docs-h-data">Data</h2>

        <section id="sec-downloads">
          <h3>Downloads</h3>
          <p>
            These files are served by this site and can be fetched directly:
          </p>
          <table class="page-table page-table-stack">
            <thead><tr><th>File</th><th>Role</th></tr></thead>
            <tbody>
              <tr>
                <td><a href="data/klawiter.json"><code>data/klawiter.json</code></a></td>
                <td>The flat entry layer this site runs on: all entries, the
                    redirect map and dataset metadata. Frontend key names, no
                    <code>@context</code>. About 10&nbsp;MB.</td>
              </tr>
              <tr>
                <td><a href="data/reconciliation.json"><code>data/reconciliation.json</code></a></td>
                <td>Authority work: location, translator and publisher
                    candidates with their source occurrences, the decisions taken
                    so far, and the contested claims left open.</td>
              </tr>
              <tr>
                <td><a href="data/locations.json"><code>data/locations.json</code></a></td>
                <td>Publication places with coordinates and the Wikidata match the
                    automatic matcher proposed, unreviewed. The reviewed place
                    authority decisions are in <code>data/reconciliation.json</code>.</td>
              </tr>
              <tr>
                <td><a href="data/triage.json"><code>data/triage.json</code></a></td>
                <td>Per-entry review signals: round-trip deviations, census
                    anomalies, missing or model-derived provenance.</td>
              </tr>
            </tbody>
          </table>
          <div class="page-actions">
            <button class="page-link-btn" data-page-act="download-dataset">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" width="14" height="14" aria-hidden="true">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                <polyline points="7 10 12 15 17 10"/>
                <line x1="12" y1="15" x2="12" y2="3"/>
              </svg>
              Download dataset (JSON)
            </button>
            <span class="page-action-status" role="status"></span>
          </div>
          <p>
            The download delivers the flat dataset together with every edition
            and authority claim the site publishes, the contested and the decided
            ones. It is the frontend projection in frontend key names, not the
            JSON-LD serialization.
          </p>
          <p>
            The canonical graphs are <strong>not</strong> served by this site;
            they live in the repository and are reachable through GitHub only:
          </p>
          <ul>
            <li>
              <a href="${gh}/data/output/klawiter.jsonld" target="_blank" rel="noopener"><code>data/output/klawiter.jsonld</code></a>
              &mdash; the flat entry layer as JSON-LD, with <code>@context</code>
            </li>
            <li>
              <a href="${gh}/data/output/editions/work-editions.jsonld" target="_blank" rel="noopener"><code>data/output/editions/work-editions.jsonld</code></a>
              &mdash; the canonical work/edition/annotation graph
            </li>
            <li>
              <a href="https://github.com/chpollin/klawiter-rescue/tree/main/data/output/reconciliation" target="_blank" rel="noopener"><code>data/output/reconciliation/</code></a>
              &mdash; candidates, decisions, contested claims, provenance and
              validation reports of the authority work
            </li>
          </ul>
        </section>

        <section id="sec-spec">
          <h3>Specification and vocabulary</h3>
          <p>
            The <code>klawiter:</code> namespace resolves to
            <a href="vocab/index.html">the vocabulary documentation</a>, which
            publishes each term with its own resolvable page: the entry type
            classes, the bibliographic and provenance properties, and the terms of
            the contested-claim model. Alongside it the entries use
            <a href="https://schema.org" target="_blank" rel="noopener">Schema.org</a>
            for standard bibliographic properties and
            <a href="http://purl.org/dc/terms/" target="_blank" rel="noopener">Dublin Core</a>
            for the full citation text; the JSON-LD <code>@context</code> maps the
            short property names onto these IRIs and travels with the canonical
            graphs.
          </p>
          <p>
            Both published graphs are constrained by SHACL shapes in the
            repository:
            <a href="${gh}/data/schema/flat-shapes.ttl" target="_blank" rel="noopener"><code>data/schema/flat-shapes.ttl</code></a>
            for the flat entry layer and
            <a href="${gh}/data/schema/work-edition-shapes.ttl" target="_blank" rel="noopener"><code>data/schema/work-edition-shapes.ttl</code></a>
            for the edition graph. Validation runs as part of the pipeline test
            suite.
          </p>
        </section>

        <section id="sec-playground">
          <h3>JSON-LD playground</h3>
          <p>
            Pick an entry and see it as a JSON-LD processor would: compact with
            the <code>@context</code> applied, expanded with all IRIs resolved,
            and as the RDF triples a processor extracts.
          </p>
          <div class="jsonld-controls">
            <div class="jsonld-search-wrap">
              <input type="text" id="jsonld-search" class="jsonld-search"
                     placeholder="Search by title..." autocomplete="off"
                     role="combobox" aria-expanded="false" aria-autocomplete="list"
                     aria-controls="jsonld-suggestions"
                     aria-label="Search entries by title">
              <div id="jsonld-suggestions" class="jsonld-suggestions hidden"
                   role="listbox" aria-label="Matching entries"></div>
            </div>
            <button class="action-btn" id="jsonld-random">Random Entry</button>
          </div>

          <div id="jsonld-stats" class="jsonld-stats"></div>

          <div class="jsonld-tabs">
            <button class="jsonld-tab active" data-tab="compact" aria-pressed="true">Compact</button>
            <button class="jsonld-tab" data-tab="expanded" aria-pressed="false">Expanded</button>
            <button class="jsonld-tab" data-tab="triples" aria-pressed="false">Triples</button>
          </div>

          <div id="jsonld-compact" class="jsonld-panel">
            <details class="jsonld-context">
              <summary>@context</summary>
              <div id="jsonld-context-code" class="jsonld-code"></div>
            </details>
            <div id="jsonld-compact-code" class="jsonld-code"></div>
          </div>
          <div id="jsonld-expanded" class="jsonld-panel jsonld-code hidden"></div>
          <div id="jsonld-triples" class="jsonld-panel hidden"></div>
        </section>

        <section id="sec-quality">
          <h3>Data quality</h3>
          <p>
            The <a href="#data/quality">Data Quality workbench</a> answers what is still
            open in the data: field completeness per entry type, the entries whose
            values are unverified or model-derived, the unresolvable
            cross-references and the undecided authority candidates, each list
            opening the affected entries directly.
          </p>
        </section>
      </section>
    </div>`;
  },

  // ---------------------------------------------------------------------------
  // Help — the body of the header's help dialog (App.openHelp)
  // ---------------------------------------------------------------------------
  help() {
    return `
      <p>
        All files are static; there is no server-side processing. Search,
        filtering and export run in the browser.
      </p>
      <h3>Search, browse, filter</h3>
      <p>
        The search field in the header and on the start page searches titles,
        publishers, locations, languages, translators and the full
        bibliographic text through a client-side index with prefix matching,
        so <em>Schach</em> matches <em>Schachnovelle</em>. Accents may be left
        out and special letters written out: <em>Muller</em> and
        <em>Mueller</em> find <em>Müller</em>, <em>Strauss</em> finds
        <em>Strauß</em>, <em>Oeuvres</em> finds <em>Œuvres</em>, and the other
        way round. This holds for whole words; a beginning such as
        <em>Loffl</em> can find fewer entries than <em>Loffler</em>. Different spellings of a name are different words, so
        <em>Stephan</em> does not find <em>Stefan</em>. The start page
        places the wiki entry types in the sections of the printed
        bibliography; a click on a count opens all entries of a type.
        In the result view the sidebar filters by type, language, period,
        location and review state; filters combine with each other and with a query, appear as
        chips above the results and are removed individually. On small screens
        the filter button in the lower right opens the same panel. Results
        sort by relevance, year or title.
      </p>
      <h3>Entry details and export</h3>
      <p>
        A click on a result opens its card, beside the list on a wide screen
        and in place on a narrower one, with the structured metadata, the
        original Klawiter entry, reprints, translations, table of contents and
        cross-references. From there an entry exports as BibTeX or RIS for
        reference managers, as JSON-LD for Linked Data workflows, or as a
        permalink of the form <code>#entry=&lt;pageId&gt;</code>. The result
        header exports the whole filtered set as one BibTeX file, which is the
        quickest way to build a working bibliography: filter to the subset,
        then import the file in Zotero through
        <strong>File &rarr; Import&hellip;</strong>. The file holds every
        publication of the listed entries, including those outside the
        filters. The full dataset is under
        <a href="#docs/downloads">Downloads</a> in the Documentation.
      </p>
      <h3>Explore and data quality</h3>
      <p>
        <a href="#stats">Explore</a> has three views: Overview, with the
        entries per decade and the language and type rankings as linked
        filters; Map, with the places of publication; and Connections, with a
        ranked list of the most-referenced entries and a translator flow
        diagram. <a href="#data/quality">Data Quality</a> shows what is still
        open in the data; <a href="#docs/quality">its section in the
        Documentation</a> says what it lists.
      </p>
      <h3>Reporting an error</h3>
      <p>
        Errors go to the issue tracker named under
        <a href="#docs/licence">Licence and contact</a>, with the entry title
        or page ID and a description of the problem.
      </p>`;
  },
};

// Delegated actions inside the static pages. Scoped to its own attribute so it
// cannot collide with the workbench dispatcher on the same container.
document.addEventListener('click', (ev) => {
  const el = ev.target.closest('#view-page [data-page-act]');
  if (!el) return;
  if (el.dataset.pageAct !== 'download-dataset') return;
  const status = el.parentNode.querySelector('.page-action-status');
  el.disabled = true;
  if (status) status.textContent = 'Preparing…';
  Export.fullDataset()
    .then(() => { if (status) status.textContent = ''; })
    .catch(err => { if (status) status.textContent = `Not downloaded: ${err.message}.`; })
    .finally(() => { el.disabled = false; });
});
