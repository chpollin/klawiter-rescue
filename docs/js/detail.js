/**
 * Detail view — expanded entry content for the result cards and #entry= links.
 *
 * Two layouts, one per audience: the read layout carries one field block in
 * which every value stands once under its own name, with the provenance class
 * and the review decision the record holds for that field, and the Klawiter
 * source underneath as the authority the fields were structured from; the
 * edit layout (localhost EIL mode) keeps the publications of that view
 * read-only and puts the editable cells, evidence snippets and authority
 * candidate blocks into the page record below them, because a patch addresses
 * the source page and not one of its publications.
 *
 * Every value row renders through RecordCard.row (record-card.js), so each
 * value names its producer on a visible button that opens its provenance
 * chain. The chains of a card are registered while it renders and drawn on
 * demand, so the card at rest repeats no value.
 */
const Detail = {
  renderInline(entry) {
    const pid = entry.sourcePageId;
    const scope = { model: { kind: 'wiki', id: entry['@id'] || `klawiter:entry/${pid}`,
      sourceText: { text: entry.fullBibliographicEntry || '' } }, chains: new Map(), marks: [] };
    const outer = this._chainScope;
    this._chainScope = scope;
    let body;
    try {
      body = App.state.editMode
        ? this._buildEditContent(entry)
        : this._buildReadContent(entry);
    } finally {
      this._chainScope = outer;
    }
    this._chains.set(pid, scope);
    // The wrapper carries the entry id, so data arriving after the first paint
    // finds every place this entry is currently rendered.
    return `<div class="entry-detail" data-entry-detail="${pid}">${body}</div>`;
  },

  // --- Provenance chains -------------------------------------------------------
  // The card being rendered collects its rows here, keyed by the id of each
  // chain panel, so the handler draws a chain from the same row object the
  // button was rendered from.

  _chainScope: null,
  _chains: new Map(),

  /** The steps of a registered chain, or '' where the card is gone. */
  chainHtml(id) {
    for (const scope of this._chains.values()) {
      const hit = scope.chains.get(id);
      if (!hit) continue;
      // A mark the source text could not draw offers no way to it.
      const p = hit.r.values[hit.i].chain.passage;
      if (p && p.markId && typeof document !== 'undefined' && document.getElementById
          && !document.getElementById(p.markId)) p.markId = null;
      return RecordCard.chainSteps(scope.model, hit.r, hit.i);
    }
    return '';
  },

  /** Open or close the chain a producer button controls. */
  toggleChain(btn) {
    const panel = document.getElementById(btn.getAttribute('aria-controls'));
    if (!panel) return;
    if (btn.getAttribute('aria-expanded') === 'true') {
      this.closeChain(panel, btn);
      return;
    }
    if (!panel.innerHTML) panel.innerHTML = this.chainHtml(panel.id);
    if (!panel.innerHTML) return;
    panel.hidden = false;
    btn.setAttribute('aria-expanded', 'true');
  },

  closeChain(panel, btn) {
    if (panel) panel.hidden = true;
    if (btn) btn.setAttribute('aria-expanded', 'false');
  },

  /** Bring a marked passage of the source text into view and focus it. */
  showMark(id) {
    const mark = document.getElementById(id);
    if (!mark) return;
    const details = mark.closest && mark.closest('details');
    if (details) details.open = true;
    const reduce = typeof window !== 'undefined' && window.matchMedia
      && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    mark.scrollIntoView({ block: 'nearest', behavior: reduce ? 'auto' : 'smooth' });
    mark.focus({ preventScroll: true });
  },

  // Words for a gap code the pipeline records with a value.
  GAP_REASONS: { ambiguous: 'occurs more than once in its scope',
    'not-verbatim': 'not verbatim in the source', normalised: 'normalised from the source wording',
    normalized: 'normalised from the source wording' },

  /** Evidence entries as a list of {value?, textStart?, textEnd?, gap?, rule?}. */
  _evidenceList(raw) {
    if (raw == null) return [];
    const one = item => (Array.isArray(item) && item.length === 2 && item.every(Number.isInteger)
      ? { textStart: item[0], textEnd: item[1] }
      : (item && typeof item === 'object' ? item : null));
    if (Array.isArray(raw) && raw.length === 2 && raw.every(Number.isInteger)) return [one(raw)];
    return (Array.isArray(raw) ? raw : [raw]).map(one).filter(Boolean);
  },

  _loose(s) {
    return String(s == null ? '' : s).normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
  },

  /**
   * The evidence the pipeline recorded for one value: a publication's
   * valueSpans, a record's fieldEvidence. A value is matched to an entry by
   * its own text and its rank among equal values, never by a search in the
   * source text.
   */
  _evidenceFor(key, entry, ctx) {
    if (ctx.statement) return null;
    const map = ctx.pub ? ctx.pub.valueSpans : entry.fieldEvidence;
    const list = this._evidenceList(map && map[ctx.evidenceKey || key]);
    if (!list.length) return null;
    if (list.some(item => item.value != null)) {
      const want = this._loose(ctx.text);
      const same = list.filter(item => item.value != null && this._loose(item.value) === want);
      return same[ctx.ordinal || 0] || null;
    }
    if (list.length === (ctx.count || 1)) return list[ctx.index || 0];
    return null;
  },

  _gapOf(ev) {
    const direct = { rule: 'rule', source: 'source', missing: 'source', absent: 'source',
      category: 'category', derived: 'derived', 'not-located': 'not-located' };
    const gap = direct[ev.gap] || 'not-located';
    const reason = ev.reason || (ev.count > 1 ? `occurs ${ev.count} times`
      : this.GAP_REASONS[ev.gap] || (direct[ev.gap] ? '' : String(ev.gap).replace(/[_-]+/g, ' ')));
    return { gap, reason, rule: ev.rule || '' };
  },

  _gapRule(entry, key) {
    const gap = (Array.isArray(entry.ruleGaps) ? entry.ruleGaps : []).find(item => item.gapField === key);
    return gap ? gap.gapRule : '';
  },

  /** Where a publication value sits when its own span is not recorded. */
  _blockScope(entry, pub) {
    const slice = pub && pub.sourceSlice;
    if (!slice) return '';
    if (Number.isInteger(slice.textStart) && Number.isInteger(slice.textEnd)) {
      return `within the block of ${this.publicationLabel(pub, entry)}, characters ${
        slice.textStart}–${slice.textEnd}`;
    }
    return 'the block of this publication is not located in the displayed text';
  },

  _passageOf(key, entry, cls, ctx) {
    if (ctx.passage) return ctx.passage;
    const ev = this._evidenceFor(key, entry, ctx);
    if (ev && Number.isInteger(ev.textStart) && Number.isInteger(ev.textEnd)) {
      return { textStart: ev.textStart, textEnd: ev.textEnd };
    }
    if (ev && ev.gap) return this._gapOf(ev);
    if (cls === 'rule-gap') return { gap: 'rule', rule: this._gapRule(entry, key) };
    if (cls === 'missing' || ctx.empty) return { gap: 'source' };
    if (key === 'categories') {
      return { gap: 'category', reason: 'a [[Category:…]] link of the page\'s wiki markup, which '
        + 'the displayed text leaves out' };
    }
    if (ctx.derivedFrom) return { gap: 'derived', reason: `read from ${ctx.derivedFrom}` };
    return { gap: 'not-located', reason: ctx.reason || '', scope: this._blockScope(entry, ctx.pub) };
  },

  _revision(item, dateKey) {
    if (item == null) return null;
    if (typeof item !== 'object') return { id: item };
    const date = item.date || item[dateKey] || item.timestamp;
    return { id: item.id != null ? item.id : item.revisionId, date: date ? String(date).slice(0, 10) : '' };
  },

  _recordOf(entry, pub, ctx) {
    const pid = entry.sourcePageId;
    const rd = entry.revisionDates || {};
    const first = rd.first != null ? this._revision(rd.first)
      : (rd.firstRevisionId != null ? this._revision({ id: rd.firstRevisionId, date: rd.firstRevisionTimestamp }) : null);
    const last = rd.last != null ? this._revision(rd.last)
      : (rd.lastRevisionId != null ? this._revision({ id: rd.lastRevisionId, date: rd.lastRevisionTimestamp }) : null);
    const human = entry.sourceRevision && entry.sourceRevision.humanRevision;
    const rec = {
      id: entry['@id'] || '',
      type: Array.isArray(entry['@type']) ? entry['@type'].join(', ') : (entry['@type'] || ''),
      sign: `Wiki page ${pid}${entry.title ? `, ${entry.title}` : ''}`,
      textId: entry.sourceTextId,
      blobId: entry.sourceBlobId,
      revision: first || last ? { first, last } : null,
      revisionNote: human ? `published from revision ${human.revisionId}` : '',
    };
    if (pub) {
      rec.publication = { id: pub.id || '', label: this.publicationLabel(pub, entry) };
      if (pub.sourceSlice) rec.block = pub.sourceSlice;
    }
    if (ctx.statement) {
      rec.extra = [`translation statement ${ctx.statementIndex + 1} of this page`];
      if (ctx.statement.sourceSlice) rec.block = ctx.statement.sourceSlice;
    }
    return rec;
  },

  _sourceFileOf() {
    const meta = typeof App !== 'undefined' && App.data && App.data._meta;
    const dump = meta && meta.sourceDump;
    if (dump && (dump.file || dump.fileName)) return { file: dump.file || dump.fileName, sha256: dump.sha256 };
    return { words: 'dump file not named in the published data' };
  },

  _producerOf(key, entry, cls, ctx) {
    if (ctx.pending) return { kind: 'person', words: 'expert-curated in this session, not yet saved' };
    if (cls === 'editor' || cls === 'expert') {
      return { kind: 'person', words: 'expert-curated through a released patch' };
    }
    if (cls === 'llm') {
      const meta = typeof App !== 'undefined' && App.data && App.data._meta;
      const llm = (meta && meta.llmEnrichment) || {};
      return { kind: 'llm', words: 'proposal of an LLM that fills a gap the rules left and '
        + 'overwrites no rule value', model: llm.model, promptSha256: llm.promptSha256,
      frozenAt: llm.frozenAt };
    }
    if (ctx.derivedFrom) return { kind: 'derived', words: `derived by rule from ${ctx.derivedFrom}` };
    if (cls === 'rule-gap') {
      return { kind: 'rule', words: 'the binding rule left this field empty', rule: this._gapRule(entry, key) };
    }
    if (cls === 'missing') return { kind: 'rule', words: 'extraction by rule found no value' };
    // `regex` is also the class of a filled field with no recorded source, so
    // no chain claims that a named rule matched.
    return { kind: 'rule', words: cls ? 'extracted by rule; no rule name is recorded for this value'
      : 'extracted by rule; the record holds no provenance class for this field' };
  },

  _stateOf(key, entry, ctx) {
    if (ctx.pending) return { state: 'edited', stateText: 'edited in this session, not yet saved' };
    const parts = [];
    let state = 'not-reviewed';
    const editedTitle = key === 'title' && ctx.pub?.provenance?.title === 'editor';
    const subject = ctx.contestedValue ?? (editedTitle ? ctx.pub.title : null);
    const claim = subject != null && typeof Edit !== 'undefined'
      && typeof Edit.openClaimOnValue === 'function' ? Edit.openClaimOnValue(entry, subject) : null;
    if (claim) {
      state = 'contested';
      parts.push('contested: an open claim stands with its evidence in this card');
    }
    const review = entry.review;
    const fields = (review && review.fields) || {};
    if (editedTitle) {
      if (!claim) {
        state = 'confirmed';
        parts.push('publication title confirmed by a person');
      }
    } else if (fields[key] && key !== 'location' && key !== 'places') {
      const producer = this.decisionProducer(review);
      parts.push(`${this._actionLabel(review, key)}${producer ? `, ${producer}` : ''}`);
      if (state !== 'contested') state = (review.fieldStates || {})[key] || review.status || 'proposed';
    }
    if (ctx.placeValue != null && ctx.placeValue === entry.location && fields.location) {
      const producer = this.decisionProducer(review);
      parts.push(`wording not reviewed; place authority ${this._actionLabel(review, 'location')}${
        producer ? `, ${producer}` : ''}`);
    }
    if (ctx.pub && ctx.pub.reviewStatus) {
      parts.push(`edition ${ctx.pub.reviewStatus}${ctx.pub.reviewProducer === 'llm-agent'
        ? ', LLM agent review, no person' : ''}${editedTitle ? '' : '; the value itself is not reviewed'}`);
    }
    if (!parts.length) parts.push('not reviewed');
    return { state, stateText: parts.join('; ') };
  },

  /** The producer, passage, record and state of one wiki value. */
  _valueChain(key, entry, ctx = {}) {
    const pub = ctx.pub || null;
    const prov = pub ? (pub.provenance || {}) : (entry._provenance || {});
    const pend = typeof App !== 'undefined' && App.state && App.state.editMode && !pub
      && typeof Edit !== 'undefined' && typeof Edit.pending === 'function'
      ? Edit.pending(entry.sourcePageId, key) : undefined;
    const full = Object.assign({}, ctx, { pending: !!pend });
    const cls = prov[ctx.classKey || key];
    const producer = this._producerOf(key, entry, cls, full);
    const state = this._stateOf(key, entry, full);
    return {
      producer: producer.kind,
      derivedFrom: ctx.derivedFrom,
      state: state.state,
      stateText: state.stateText,
      chain: {
        passage: this._passageOf(key, entry, cls, full),
        record: this._recordOf(entry, pub, full),
        sourceFile: this._sourceFileOf(),
        producer,
      },
    };
  },

  /** Plain text of a value's markup, for the Value step of its chain. */
  _plain(html) {
    const entities = { amp: '&', lt: '<', gt: '>', quot: '"', '#39': "'", nbsp: ' ' };
    return String(html == null ? '' : html).replace(/<[^>]*>/g, ' ')
      .replace(/&(amp|lt|gt|quot|#39|nbsp);/g, (m, name) => entities[name])
      .replace(/\s+/g, ' ').trim();
  },

  /** Re-render every open detail of one entry after late data arrived. */
  _refresh(pid) {
    if (typeof document === 'undefined' || !document.querySelectorAll) return;
    const entry = App.entryMap && App.entryMap.get(pid);
    if (!entry) return;
    for (const el of document.querySelectorAll(`[data-entry-detail="${pid}"]`)) {
      el.outerHTML = this.renderInline(entry);
    }
    if (typeof App.revealPublication === 'function') App.revealPublication();
    if (typeof App.refreshCardMeta === 'function') App.refreshCardMeta(pid);
  },

  // --- Publication layer -----------------------------------------------------
  // A source page can document several publications. The layer ships inline in
  // the record or as a per-page file, so the card reads whichever the dataset
  // provides and fetches the file at most once per page and session.

  _pubCache: new Map(),

  _publicationState(entry) {
    if (Array.isArray(entry.publications) && entry.publications.length) {
      return { status: 'ready', publications: entry.publications,
               nameVariants: entry.nameVariants || [] };
    }
    if (!(Number(entry.publicationCount) > 0)) return { status: 'absent' };
    return this._pubCache.get(entry.sourcePageId) || { status: 'idle' };
  },

  loadPublications(entry) {
    const pid = entry.sourcePageId;
    if (typeof fetch !== 'function') {
      const state = { status: 'failed', error: 'no fetch in this context',
                      promise: Promise.resolve() };
      this._pubCache.set(pid, state);
      return state.promise;
    }
    const state = { status: 'loading' };
    state.promise = fetch(`data/publications/${pid}.json`)
      .then(resp => {
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        return resp.json();
      })
      .then(doc => {
        this._pubCache.set(pid, {
          status: 'ready',
          publications: doc.publications || [],
          nameVariants: doc.nameVariants || [],
          promise: state.promise,
        });
      })
      .catch(err => {
        this._pubCache.set(pid, { status: 'failed', error: err.message, promise: state.promise });
      });
    this._pubCache.set(pid, state);
    return state.promise;
  },

  // One place for the help text of a named thing, so a label, a flag line and
  // a head text carry the same sentence wherever they are rendered. A phone
  // shows no tooltip, so nothing but an identifier, a code or a source phrase
  // lives here alone; every sentence explains what the visible line already
  // names.
  HELP: {
    'Title': 'The title of this publication as the source records it.',
    'Original title': 'The title of the work in its original language, where the source names it.',
    'Year': 'The year of publication the record holds for this page.',
    'Year of publication': 'The year of publication the record holds for this page.',
    'Language': 'The language of the publication; the tooltip of this label names the registered subtag.',
    'Place of publication': 'The place or places of the imprint, in the wording of the source.',
    'Location': 'The place of the imprint, in the wording of the source.',
    'Publisher': 'The publisher of the imprint, in the wording of the source.',
    'Extent': 'The extent of the publication.',
    'Extent (as in source)': 'The extent in the notation of the source, with the number the record holds beside it.',
    'Extent (numbered)': 'The numbered extent the record holds; the source carries no notation this can quote.',
    'Pages': 'The numbered extent the record holds for this page.',
    'Credits': 'The people the source credits for this publication, each under the role the record assigns.',
    'Contents': 'The parts this publication contains, with their pages and their own credits.',
    'Published in': 'The journal or volume this contribution appeared in.',
    'Online': 'An address printed in the source for this publication.',
    'Series': 'The series this publication belongs to, with its volume number.',
    'Note': 'What the source states about this publication beyond the named fields.',
    'Translator': 'The translator the flat projection holds for this page.',
    'Reprints': 'Reprints the source page lists.',
    'Translations': 'Translations the source page lists.',
    'See also': 'Cross-references the source page makes to other entries.',
    'Categories': 'The categories the source page is filed under; each opens the entries of that category.',
    'Name variant': 'A spelling in the source close to a credited name; both stand, and no identity is asserted.',
    'Open for review': 'What the extraction or repair rules leave open on this value; the tooltip names the flag code.',
    'Page kind': 'What this source page documents, and how many publications stand on it.',
    'Review status': 'The review decision the dataset holds for this entry, under the session state where one is open. It names the fields the decision covers; every other field is unreviewed.',
    'Authority candidates': 'Authority records proposed for this value; a decision applies to every entry carrying it.',
    'Authority status': 'Open authority claims on this entry.',
    'Edition confirmed': 'The edition graph holds this publication as an edition reviewed against its exact source slice.',
    'Edition proposed': 'The edition graph holds this publication as a deterministic proposal that no review has confirmed yet.',
    'Edition contested': 'The edition graph holds the work binding of this publication open under a contested claim.',
    'Imprint (as in source)': 'The imprint line of this publication in the wording of the source; place and publisher are read from it.',
    'Imprint': 'Each publisher of a joint imprint with its own place, in the wording and order of the source.',
    'Translation': 'One translation the source page lists, as the record reads it: language, title, place and year.',
    'Passage': 'Where this publication was read from in the source text, with the checksum of that passage.',
    'Period': 'The historical period the publication years of this entry fall into.',
    'Years in source': 'Every publication year the source page records across its editions and notes.',
    'Places in source': 'Every place of publication the source page records across its editions.',
    'Print citations': 'Print bibliography addresses cited on this wiki page.',
    'Page classification': 'How the pipeline classifies the structure of this wiki page, with the rule and evidence.',
  },

  /** Help text for a named thing, empty where the dictionary is silent. */
  helpText(label, extra) {
    return [this.HELP[label], extra].filter(Boolean).join(' ').replace(/\s+/g, ' ').trim();
  },

  /** Title attribute for a named thing, empty where the dictionary is silent. */
  help(label, extra) {
    const text = this.helpText(label, extra);
    return text ? ` title="${esc(text)}"` : '';
  },

  REVIEW_ACTION_LABELS: { confirm: 'confirmed', correct: 'corrected', unresolved: 'unresolved',
                          reject: 'rejected' },

  // The same actions where an LLM agent decided: only a person or an exact
  // rule confirms, so its decision stands as a proposal (knowledge/data.md).
  PROPOSAL_ACTION_LABELS: { confirm: 'link proposed', correct: 'corrected link proposed',
                            reject: 'rejection proposed', unresolved: 'unresolved' },

  // Who produced a decision, named beside its state word: rule, LLM agent or
  // person. The pipeline names the producer class of every decision; the
  // decider roles below serve records built before it did. A person reaches
  // the review object only through a released human patch, which apply_patches
  // marks `approved` under the editor role.
  PRODUCER_WORDS: { 'llm-agent': 'LLM agent', person: 'person', rule: 'rule' },
  DECIDER_PRODUCERS: { 'independent-verification-agent': 'LLM agent',
                       'main-instance': 'LLM agent',
                       'repository-ground-truth-fixture': 'test fixture' },

  /**
   * "LLM agents, source occurrence checked, no person", "person", or the
   * unclassified decider string. A proposal names its evidence with its
   * producer, as the pipeline states it in `basis`.
   */
  decisionProducer(review) {
    if (!review) return '';
    const by = review.reviewed_by;
    const editorRole = typeof Edit !== 'undefined' && Edit.EDITOR_ROLE;
    if (review.status === 'approved' || (by && by === editorRole)) return 'person';
    if (review.basis) return String(review.basis).replace(/^proposed by /, '');
    if (this.PRODUCER_WORDS[review.producer]) return this.PRODUCER_WORDS[review.producer];
    if (this.DECIDER_PRODUCERS[by]) return this.DECIDER_PRODUCERS[by];
    return by ? `unclassified decider ${by}` : 'decider not recorded';
  },

  /** The words for a field decision, a proposal where an LLM agent made it. */
  _actionLabel(review, field) {
    const action = ((review && review.fields) || {})[field];
    const states = (review && review.fieldStates) || {};
    const labels = states[field] === 'proposed' ? this.PROPOSAL_ACTION_LABELS
      : this.REVIEW_ACTION_LABELS;
    return labels[action] || action;
  },

  /** The producer as visible text after a state word, read in one phrase. */
  _producerNote(review) {
    const producer = this.decisionProducer(review);
    if (!producer) return '';
    const verb = review.status === 'proposed' ? 'by ' : 'decided by ';
    return `<span class="decision-producer">, <span class="visually-hidden">${verb}</span>`
      + `${esc(producer)}</span>`;
  },

  // Review decision on one field, from the dataset review object. Its scope
  // is that field alone: a decided place says nothing about year or translator.
  // A place decision is about the authority record of one place value, so it
  // stands at that value (_placeList) rather than at a label over a list.
  _fieldReview(fieldName, entry) {
    if (fieldName === 'location' || fieldName === 'places') return '';
    const fields = entry && entry.review && entry.review.fields;
    const action = fields && fields[fieldName];
    if (!action) return '';
    return `<span class="field-review field-review-${esc(action)}">`
      + `<span class="visually-hidden">Decision on this field alone: </span>${
      esc(this._actionLabel(entry.review, fieldName))}</span>${this._producerNote(entry.review)}`;
  },

  /** The place decision of the review object, at the value it was made on. */
  _placeReview(entry) {
    const fields = entry && entry.review && entry.review.fields;
    const action = fields && fields.location;
    if (!action) return '';
    return ` <span class="field-review field-review-${esc(action)}">`
      + `<span class="visually-hidden">Place authority link </span>${
      esc(this._actionLabel(entry.review, 'location'))}</span>${this._producerNote(entry.review)}`;
  },

  /** What a field decision of the review object is about, in a reader's words. */
  REVIEW_SCOPES: { location: 'place authority', publisher: 'publisher', translator: 'translator',
                   pageCount: 'extent', title: 'title' },

  /** "Place authority" for a review object deciding the place authority alone. */
  reviewScope(review) {
    // The projection states the decided fields as `scope` since frontend
    // schema 1.4; records before it carry them as the keys of `fields`.
    const fields = review && Array.isArray(review.scope) && review.scope.length
      ? review.scope
      : Object.keys((review && review.fields) || {});
    if (!fields.length) return '';
    const words = fields.map(field => this.REVIEW_SCOPES[field] || field).join(' and ');
    return words.charAt(0).toUpperCase() + words.slice(1);
  },

  // `reviewed` is the weakest status: a candidate link was refused, and
  // nothing was verified by it.
  REVIEW_WORDS: { proposed: 'proposed', confirmed: 'confirmed', contested: 'contested',
                  approved: 'expert-reviewed', reviewed: 'candidate rejected' },

  /** Open authority claims the entry carries; a decided claim no longer contests. */
  _openAuthorityClaims(entry) {
    if (typeof Edit.authorityClaimsFor !== 'function') return [];
    return (Edit.authorityClaimsFor(entry) || []).filter(claim => claim.decisionStatus !== 'decided');
  },

  // Review chip: the dataset projection (entry.review, built by the pipeline
  // from decided reconciliation subjects and applied patches) layered under
  // the live session state, which wins because it is newer. "edited" is the
  // session state alone; "approved" stays reserved for the dataset. A
  // decision covers the fields its review object names, so the chip names
  // them, and an open authority claim the page carries is said beside it.
  _reviewChip(entry) {
    const classes = { unreviewed: 'review-unreviewed', proposed: 'review-agent',
      confirmed: 'review-approved', reviewed: 'review-reviewed',
      contested: 'review-contested', approved: 'review-approved', edited: 'review-edited' };
    const st = Edit.entryStatus(entry.sourcePageId);
    const dataset = entry.review && entry.review.status;
    const status = st.pending ? st.status : (dataset || 'unreviewed');
    let label;
    if (st.pending) label = 'Edited';
    else if (!dataset) label = 'Unreviewed';
    else {
      const word = this.REVIEW_WORDS[dataset] || String(dataset).replace(/[_-]+/g, ' ');
      const scope = this.reviewScope(entry.review);
      label = scope ? `${scope} ${word}` : word.charAt(0).toUpperCase() + word.slice(1);
    }
    const by = !st.pending && dataset && entry.review.reviewed_by
      ? `${dataset === 'proposed' ? 'Proposed' : 'Decided'} by ${entry.review.reviewed_by}.`
      : '';
    const note = st.pending ? ' <span class="review-pending">unsaved</span>' : '';
    const producer = !st.pending && dataset ? this._producerNote(entry.review) : '';
    const open = status === 'contested' ? [] : this._openAuthorityClaims(entry);
    const nouns = [...new Set(open.map(claim => this.CLAIM_NOUNS[claim.entityType] || 'authority'))];
    const claimText = `open ${esc(nouns.join(' and '))} claim`;
    // "Unreviewed" is the state of nearly every record; the result list states
    // it once, so the chip appears only where the state deviates from it.
    if (status === 'unreviewed') {
      if (!nouns.length) return '';
      return `<span class="review-chip review-unreviewed"${this.help('Review status', by)}><span
        class="review-claim-note">${claimText.charAt(0).toUpperCase() + claimText.slice(1)}</span></span>`;
    }
    const claims = nouns.length ? `, <span class="review-claim-note">${claimText}</span>` : '';
    return `<span class="review-chip ${classes[status] || 'review-other'}"${
      this.help('Review status', by)}>${esc(label)}${producer}${note}${claims}</span>`;
  },

  // Editable cell for a provenance-tracked field (edit mode only). A pending
  // correction is the newer state and is what the field shows; the superseded
  // dataset value stays visible beside it. An empty field shows a placeholder
  // and an explicit Add control, so typing into it is recorded as Add.
  _editableValue(fieldName, entry) {
    const pid = entry.sourcePageId;
    const pend = Edit.pending(pid, fieldName);
    const raw = entry[fieldName];
    const original = raw != null && raw !== '' ? String(raw) : '';
    const shown = pend && pend.action !== 'accept'
      ? (pend.newValue == null ? '' : String(pend.newValue))
      : original;
    const has = shown !== '';
    const ph = has ? '' : ' data-placeholder="add value…"';
    const label = Edit.FIELD_LABELS[fieldName] || fieldName;
    const field = `<span class="editable-field${has ? '' : ' editable-empty'}" contenteditable="true"
      role="textbox" aria-label="${esc(label)}"
      data-field="${fieldName}" data-pid="${pid}"
      data-original="${esc(original)}" data-rendered="${esc(shown)}"${ph}>${has ? esc(shown) : ''}</span>`;
    const superseded = pend && pend.action === 'correct' && pend.oldValue
      ? ` <span class="field-superseded" title="Value before this correction">${esc(String(pend.oldValue))}</span>`
      : '';
    const add = has ? '' : ` <button class="field-btn field-add" data-act="add-focus"
      data-field="${fieldName}" data-pid="${pid}">+ Add ${esc(label)}</button>`;
    return field + superseded + add;
  },

  // Per-field action controls: Accept on a present value, Undo on a pending one.
  _fieldControls(fieldName, entry) {
    const pid = entry.sourcePageId;
    const pend = Edit.pending(pid, fieldName);
    const has = entry[fieldName] != null && entry[fieldName] !== '';
    let inner = '';
    if (pend) {
      inner += `<span class="field-action field-action-${pend.action}">${pend.action}</span>`;
      inner += `<button class="field-btn field-revert" title="Undo" data-act="revert"
        data-field="${fieldName}" data-pid="${pid}">↺</button>`;
    } else if (has) {
      inner += `<button class="field-btn field-accept" title="Accept this value" data-act="accept"
        data-field="${fieldName}" data-pid="${pid}">✓</button>`;
    }
    return inner ? ` <span class="field-controls">${inner}</span>` : '';
  },

  // Marker on a field a verify.py flag points at (rank 0-2 triage hint).
  // Provenance-class hints carry no extra marker: the provenance badge
  // already says llm / missing on the same row.
  _triageFlag(fieldName, entry) {
    const hint = Edit.triageHints(entry).find(h => h.field === fieldName && h.rank <= 2);
    if (!hint) return '';
    const detail = hint.detail ? `: ${String(hint.detail).replace(/\s+/g, ' ')}` : '';
    return ` <span class="triage-flag" title="${esc(hint.label + detail)}">!</span>`;
  },

  // Source evidence beside a tracked field (increment 3): the passage of the
  // entry source holding the value, or — when no field-precise span is
  // derivable — the whole source text, collapsible. The fallback is the
  // honest variant: it does not pretend to a segmentation it cannot derive.
  _fieldEvidence(fieldName, entry) {
    const ev = Edit.evidence(entry, fieldName);
    if (ev) {
      const multi = ev.count > 1
        ? ` <span class="evidence-count" title="The value occurs more than once in the source; on multi-edition pages the excerpt can come from a different edition block.">${ev.count} occurrences</span>`
        : '';
      return `<div class="field-evidence">${esc(ev.before)}<mark>${esc(ev.match)}</mark>${esc(ev.after)}${multi}</div>`;
    }
    if (!entry.fullBibliographicEntry) return '';
    return `<details class="field-evidence-fallback">
      <summary>No field-precise excerpt derivable — full source text</summary>
      <div class="field-evidence-full">${esc(entry.fullBibliographicEntry)}</div>
    </details>`;
  },

  // Build the edit-mode cell (editable value + controls + source evidence).
  // The evidence is a block of its own, so the contested mark stands before it.
  _editCell(fieldName, entry) {
    return this._editableValue(fieldName, entry)
      + this._triageFlag(fieldName, entry)
      + this._fieldControls(fieldName, entry)
      + (fieldName === 'location' ? this._contestedMark(entry, entry.location) : '');
  },

  // How many displayed entries a subject-level authority decision covers.
  _subjectReach(count) {
    if (!count || count < 2) return '';
    return ` <span class="subject-reach" title="A decision on this name applies to every entry carrying it.">applies to ${count} entries</span>`;
  },

  // Authority candidate block for the three reconciled subject kinds:
  // 'location', 'person' (translator) and 'publisher'. Location and agent
  // subjects differ only in the lookup and in how the reach is counted, so
  // they share one renderer. "Keep unresolved" is available for every kind
  // because each subject carries the source occurrences the pipeline requires
  // as the evidence behind an unresolved decision.
  _authorityCell(entry, kind) {
    const pid = entry.sourcePageId;
    const isLocation = kind === 'location';
    const review = isLocation
      ? Edit.locationReconciliation(entry)
      : Edit.agentReconciliation(entry, kind);
    if (!review) {
      return isLocation
        ? '<span class="missing-value">No reconciliation record</span>'
        : '<span class="missing-value">No candidate record (below occurrence threshold)</span>';
    }
    const pending = isLocation
      ? Edit.pendingLocationDecision(pid)
      : Edit.pendingAgentDecision(kind, review.name);
    const decision = pending || review.decision;
    // An LLM agent's decision stays a proposal; its action is named as one.
    const proposal = !pending && review.decisionState === 'proposed';
    const proposed = decision && proposal
      ? `${this.PROPOSAL_ACTION_LABELS[decision.action] || decision.action} by LLM agent, no person`
      : '';
    const status = pending
      ? 'pending editor decision'
      : (decision ? (proposed || decision.action) : 'proposal only');
    const published = review.publishable
      ? ` <a class="wikidata-link" href="${esc(review.publishable.uri)}" target="_blank" rel="noopener">published link</a>`
      : '';
    const reach = this._subjectReach(isLocation
      ? App.entries.filter(e => e.location === entry.location).length
      : review.occurrences);
    const attrs = `data-pid="${pid}" data-kind="${esc(kind)}"`;
    const candidates = (review.candidates || []).map(candidate => {
      const score = candidate.score == null ? '' : `, score ${candidate.score}`;
      const verdict = this._candidateVerdict(decision, candidate, proposal);
      const mark = verdict
        ? ` <span class="candidate-verdict candidate-${verdict}">${verdict}</span>`
        : '';
      return `<li><a href="${esc(candidate.uri)}" target="_blank" rel="noopener">${esc(candidate.label)} (${esc(candidate.qid)})</a>${score}${mark}
        <button class="reconciliation-btn" ${attrs} data-act="confirm" data-qid="${esc(candidate.qid)}">${
          verdict === 'rejected' || verdict === 'rejection proposed' ?'Confirm instead' : 'Confirm'}</button></li>`;
    }).join('');
    const revert = pending
      ? `<button class="reconciliation-btn" ${attrs} data-act="undo">Undo pending</button>`
      : '';
    return `<div class="reconciliation-block">
      <div><strong>${esc(status)}</strong>${published}${reach}</div>
      ${candidates ? `<ul>${candidates}</ul>` : '<div>No candidate available.</div>'}
      <div class="reconciliation-actions">
        <button class="reconciliation-btn" ${attrs} data-act="reject">Reject candidates</button>
        <button class="reconciliation-btn" ${attrs} data-act="unresolved">Keep unresolved</button>
        ${revert}
      </div>
    </div>`;
  },

  /**
   * What the recorded decision says about one candidate. A correction names
   * the matcher QID it replaced as `rejectedQid`; a rejection without one
   * refuses every candidate of the subject.
   */
  _candidateVerdict(decision, candidate, proposal) {
    if (!decision || !candidate) return '';
    const rejected = proposal ? 'rejection proposed' : 'rejected';
    if (decision.rejectedQid && decision.rejectedQid === candidate.qid) return rejected;
    if (decision.action === 'reject' && !decision.rejectedQid) return rejected;
    if ((decision.action === 'confirm' || decision.action === 'correct')
        && decision.qid === candidate.qid) return proposal ? 'proposed' : 'accepted';
    return '';
  },

  // A claim names what it contests, so the heading takes the noun of its
  // subject; the identifier and the standing rule behind it are what only an
  // occasional desktop check needs, so they are the tooltip of that heading.
  CLAIM_NOUNS: { location: 'place', person: 'person', publisher: 'publisher' },

  // The claim block is addressed per card, because a claim reached from its
  // source pages stands in several cards of one list.
  _claimAnchor(entry, claimId) {
    return `claim-${entry.sourcePageId}-${String(claimId).replace(/[^A-Za-z0-9]+/g, '-')}`;
  },

  /**
   * The word "contested" at the one value an open claim is about.
   *
   * The claim block carries the competing interpretations and the evidence,
   * but it stands below every field of the card, so the value it contests has
   * to say so where it is read. A claim applies only where its subject is
   * that value word for word; a compound imprint is not split at its commas.
   */
  _contestedMark(entry, value) {
    const claim = typeof Edit.openClaimOnValue === 'function'
      ? Edit.openClaimOnValue(entry, value)
      : null;
    if (!claim) return '';
    const tip = this.help(null,
      'An open claim contests this value. It stands with its evidence in this card.');
    return ` <a class="contested-mark"
      href="#${this._claimAnchor(entry, claim.claimId)}"${tip}>contested</a>`;
  },

  /**
   * The places of an imprint, each with what was decided about it.
   *
   * The authority record and the review decision of the record belong to the
   * one value they were made on (entry.location), and an open claim to the
   * value it names, so each mark follows its own value rather than the list.
   */
  _placeList(entry, places) {
    return places.map(place => this._placeHtml(entry, place)).join(', ');
  },

  _placeHtml(entry, place) {
    let out = esc(place);
    if (place === entry.location && entry.locationSameAs) {
      out += ` <a class="wikidata-link" href="${esc(entry.locationSameAs)}" target="_blank"
        rel="noopener" title="Place authority record for ${esc(place)}">Wikidata</a>`;
    }
    if (place === entry.location) out += this._placeReview(entry);
    return out + this._contestedMark(entry, place);
  },

  /** The places as row values, each with its own chain and its own marks. */
  _placeValues(entry, places, key) {
    return places.map(place => ({ html: this._placeHtml(entry, place), text: place,
      key: key === 'location' && place !== entry.location ? 'allLocations' : key,
      ctx: { placeValue: place, contestedValue: place } }));
  },

  _claimHeading(noun, claim, rule) {
    const tip = this.help(null, `${claim.claimId} ${rule}`);
    const text = claim.decisionStatus === 'decided'
      ? `${noun.charAt(0).toUpperCase()}${noun.slice(1)} assignment decided`
      : `Contested ${noun} assignment, decision open`;
    return `<h3 class="contested-claim-heading"${tip}>${esc(text)}</h3>`;
  },

  // A checksum is read by its ends; the full value stays one tooltip away.
  _checksum(value) {
    const hex = String(value || '');
    const short = hex.length > 12 ? `${hex.slice(0, 4)}…${hex.slice(-4)}` : hex;
    return `<span class="checksum" title="SHA-256 ${esc(hex)}">${esc(short)}</span>`;
  },

  // The tail of an authority IRI is the identifier a reader recognises; the
  // address itself is what the link resolves to.
  _authorityLink(uri) {
    const id = String(uri).split('/').filter(Boolean).pop();
    return `<a href="${esc(uri)}" target="_blank" rel="noopener"
      title="${esc(uri)}">${esc(id)}</a>`;
  },

  _contestedAuthorityCell(entry) {
    const claims = Edit.authorityClaimsFor(entry);
    if (!claims.length) return '';
    const rendered = claims.map(claim => {
      const noun = this.CLAIM_NOUNS[claim.entityType] || 'authority';
      const interpretations = (claim.interpretations || []).map(item => {
        const proposedObject = item.proposedObject && item.proposedObject['@id'];
        const object = proposedObject
          ? `, ${this._authorityLink(proposedObject)}`
          : '';
        const status = claim.decisionStatus === 'decided' && item.status
          ? ` (${esc(item.status)})` : '';
        return `<li>${esc(item.label)}${object}${status}</li>`;
      }).join('');
      const evidence = (claim.sourceEvidence || []).map(item =>
        `<li>Page ${esc(item.sourcePageId)}, line ${esc(item.sourceLine)}: ${esc(item.sourceValue)}
          ${this._checksum(item.sourceTextSha256)}</li>`
      ).join('');
      const history = this._authorityHistory(claim);
      const notes = (claim.reviewNotes || []).map(note => `<li>${esc(note)}</li>`).join('');
      return `<article class="contested-claim" id="${this._claimAnchor(entry, claim.claimId)}"
        tabindex="-1">
        ${this._claimHeading(noun, claim, claim.decisionStatus === 'decided'
          ? '— decided and revisable; the decision and the rejected readings stay part of the data.'
          : '— the claim stays part of the data, no interpretation is emitted as a confirmed schema:sameAs relation.')}
        <h4>${claim.decisionStatus === 'decided' ? 'Interpretations' : 'Competing interpretations'}</h4>
        <ul>${interpretations}</ul>
        <h4>Source evidence</h4>
        <ul>${evidence}</ul>
        <h4>Review history</h4>
        <ul>${history}</ul>
        ${notes ? `<h4>Review notes</h4><ul>${notes}</ul>` : ''}
      </article>`;
    }).join('');
    return `<div class="contested-status" role="status">${rendered}</div>`;
  },

  ACTION_WORDS: { confirm: 'confirmed', reject: 'rejected', correct: 'corrected',
    unresolved: 'left unresolved' },

  /**
   * One step of a review history, opened as a list item: the producer the
   * card head names for the same decider, then the action in plain words. The
   * raw role and the decision identifier stay in the tooltip.
   */
  _historyStep(item) {
    const producer = this.decisionProducer({ reviewed_by: item.decidedBy, producer: item.producer });
    const action = this.ACTION_WORDS[item.action] || String(item.action || '');
    const tip = [item.decidedBy, item.decisionId].filter(Boolean).join(', ');
    return `<li title="${esc(tip)}">${esc(producer)}: ${esc(action)}${
      item.basis ? ` <span class="field-sub">(${esc(item.basis)})</span>` : ''}`;
  },

  /** The decisions of an authority claim in plain words, with their basis. */
  _authorityHistory(claim) {
    return (claim.reviewHistory || []).map(item => `${this._historyStep(item)}</li>`).join('');
  },

  /**
   * An open source-revision claim: the wiki's automatic "Redirect fixer"
   * wrote a redirect over this page, and the text it replaced is not in the
   * dump, so the redirect is withheld rather than followed. Shown where a
   * reader reaches the page by its identifier, its title or a reference.
   */
  withheldRedirectBlock(claim) {
    const pid = String(claim.subject && claim.subject['@id'] || '').split('/').pop();
    const readings = (claim.interpretations || [])
      .map(item => `<li>${esc(item.label)}</li>`).join('');
    const evidence = (claim.sourceEvidence || []).map(item =>
      `<li>Page ${esc(item.sourcePageId)}, text ${esc(item.sourceTextId)}: <code>${
        esc(item.sourceValue || item.sourceText)}</code> ${this._checksum(item.sourceTextSha256)}</li>`
    ).join('');
    const history = (claim.reviewHistory || []).map(item => {
      const trail = (item.evidence || []).filter(line => !/\.json\b/.test(line))
        .map(line => `<li>${esc(line)}</li>`).join('');
      return `${this._historyStep(item)}${
        trail ? `<ul class="detail-list">${trail}</ul>` : ''}</li>`;
    }).join('');
    return `<article class="contested-claim withheld-redirect" id="withheld-${esc(pid)}" tabindex="-1">
      <h2 class="contested-claim-heading"${this.help(null, `${claim.claimId} — the page is not
        resolved as a redirect while the claim is open.`)}>${esc(claim.subject.name)}: redirect
        withheld, decision open</h2>
      <h4>Competing interpretations</h4>
      <ul>${readings}</ul>
      <h4>Source evidence</h4>
      <ul>${evidence}</ul>
      <h4>Review history</h4>
      <ul>${history}</ul>
    </article>`;
  },

  /**
   * The revision a restored page is published from, and why. The Redirect
   * fixer overwrote these pages after the compiler's last edit; the record
   * states the revision taken and the later ones set aside.
   */
  _sourceRevisionNote(entry) {
    const rev = entry.sourceRevision;
    if (!rev || !rev.humanRevision) return '';
    const human = rev.humanRevision;
    const date = human.timestamp ? String(human.timestamp).slice(0, 10) : '';
    const by = [human.actor ? `by ${esc(human.actor)}` : '', date ? `of ${esc(date)}` : '']
      .filter(Boolean).join(' ');
    const later = (rev.fixerRevisions || []).map(item =>
      `<li>Revision ${esc(item.revisionId)}${item.timestamp
        ? `, ${esc(String(item.timestamp).slice(0, 10))}` : ''}${
        item.comment ? `: ${esc(item.comment)}` : ''}</li>`).join('');
    // decidedBy is a sentence in the record ("decided by the main instance ...").
    const decided = rev.decidedBy ? String(rev.decidedBy) : '';
    const tip = this.help(null, [rev.decisionId,
      decided ? `${decided.charAt(0).toUpperCase()}${decided.slice(1)}.` : ''].filter(Boolean).join(' '));
    return `<div class="source-revision" role="note">
      <p class="review-flag"${tip}><span class="review-flag-label">Source revision</span>
        Published from revision ${esc(human.revisionId)} ${by}.${
        rev.reason ? ` ${esc(rev.reason)}` : ''}</p>
      ${later ? `<details class="source-revision-later"><summary>Later revisions not
        published</summary><ul class="detail-list">${later}</ul></details>` : ''}
    </div>`;
  },

  /**
   * The publication an edition claim is about: the edition identifier the
   * publication carries, or the shared tail of the two identifiers
   * (klawiter:edition/4916-2016-b and klawiter:publication/4916-2016-b).
   */
  _claimPublicationIndex(claim, publications) {
    const subject = String(claim.subject || '');
    const tail = subject.slice(subject.lastIndexOf('/') + 1);
    return (publications || []).findIndex(pub => (pub.editionId && pub.editionId === subject)
      || (tail && String(pub.id || '').endsWith(`/${tail}`)));
  },

  // A decided claim keeps its block: the accepted and the rejected reading,
  // the review history with the decision and what the decision left open stay
  // readable, because the decision is revisable and this is its record.
  _editionClaimArticle(claim) {
    const decided = claim.decisionStatus === 'decided';
    const interpretations = claim.interpretations.map(item =>
      `<li title="${esc(item.proposedObject)}">${esc(item.label)}${
        decided ? ` (${esc(item.status)})` : ''}
        <span class="field-sub">${esc(item.basis)}</span></li>`
    ).join('');
    const history = claim.reviewHistory.map(item =>
      `<li title="${esc(item.reviewId)}">${esc(item.reviewer)}: ${esc(item.outcome)}${
        item.date ? `, ${esc(item.date)}` : ''}${
        item.basis ? ` (${esc(item.basis)})` : ''}</li>`
    ).join('');
    const notes = (claim.reviewNotes || []).map(note => `<li>${esc(note)}</li>`).join('');
    const heading = decided
      ? `<h3 class="contested-claim-heading"${this.help(null, `${claim.claimId} — decided and
        revisable; the accepted reading is the edition's schema:exampleOfWork relation, the
        rejected one stays part of the data without it.`)}>Work identity decided</h3>`
      : `<h3 class="contested-claim-heading"${this.help(null, `${claim.claimId} — the edition stays part
        of the data, none of the interpretations is emitted as a confirmed schema:exampleOfWork
        relation.`)}>Contested work identity, decision open</h3>`;
    return `<article class="contested-claim">
      ${heading}
      <h4>${decided ? 'Interpretations' : 'Competing interpretations'}</h4>
      <ul>${interpretations}</ul>
      <h4>Review history</h4>
      <ul>${history}</ul>
      ${notes ? `<h4>Open for review</h4><ul>${notes}</ul>` : ''}
      <p class="contested-source">Page ${claim.source.sourcePageId}, characters
        ${claim.source.selector[0]}–${claim.source.selector[1]}
        ${this._checksum(claim.source.sliceSha256)}</p>
    </article>`;
  },

  /**
   * Edition claims that no rendered publication takes, as one section after
   * the publications. A claim whose publication is on the card stands in
   * that publication's block instead (_publicationSection).
   */
  _contestedClaimsBlock(entry, claims) {
    const list = claims || Edit.editionClaimsFor(entry);
    if (!list.length) return '';
    const rendered = list.map(claim => this._editionClaimArticle(claim)).join('');
    const open = list.some(claim => claim.decisionStatus !== 'decided');
    return `<section class="detail-section contested-claims" aria-label="${
      open ? 'Contested claims' : 'Decided claims'}">${rendered}</section>`;
  },

  // Ordered attention hints for the entry (edit mode): where checking is most
  // urgent, by data signal. A priority aid, not a quality or workflow score.
  _triageBlock(entry) {
    const hints = Edit.triageHints(entry);
    if (!hints.length) return '';
    const items = hints.map(h => {
      const field = h.field ? `<strong>${esc(Edit.FIELD_LABELS[h.field] || h.field)}</strong> — ` : '';
      const detail = h.detail
        ? `: <span class="triage-detail">${esc(String(h.detail).replace(/\s+/g, ' '))}</span>`
        : '';
      return `<li class="triage-rank-${h.rank}">${field}${esc(h.label)}${detail}</li>`;
    });
    return `<div class="triage-hints">
      <div class="triage-hints-head" title="Priority aid from existing data signals (provenance layer, verification flags, census). Not a quality measure.">Review hints</div>
      <ul>${items.join('')}</ul>
    </div>`;
  },

  // ---------------------------------------------------------------------------
  // Read layout — one field block in which every value stands once under its
  // own name, then the claims, then the source it was structured from.
  // ---------------------------------------------------------------------------

  _buildReadContent(entry) {
    const state = this._publicationState(entry);
    if (state.status === 'idle') {
      this.loadPublications(entry).then(() => this._refresh(entry.sourcePageId));
    }
    let html = this._publicationView(entry, state);

    // Contested claims stay visible to every reader: openness is part of the
    // published data, not an edit-mode extra. A missing claim file is said
    // here, where the claims would stand, so it does not read as a clean page.
    html += this._claimsLoadNote();
    const contestedAuthority = this._contestedAuthorityCell(entry);
    if (contestedAuthority) html += contestedAuthority;
    html += this._contestedClaimsBlock(entry, this._unplacedEditionClaims(entry, state));
    html += this._sourceRevisionNote(entry);

    // On the permalink route the source is what the reader checks the fields
    // against, so it stands open beside them. In a result list it stays
    // collapsed below, unless it is all the expansion has, where one collapsed
    // line reads as empty.
    const legend = RecordCard.legend(RecordCard.familiesIn(html));
    if (App.state.singleEntry && entry.fullBibliographicEntry) {
      return `<div class="rc-split detail-split"><div class="rc-values">${html}${legend}</div>`
        + `${this._sourceAside(entry, state)}</div>${this._actionBar(entry)}`;
    }
    html += legend;
    html += this._sourceBlock(entry, App.state.singleEntry || html === '', state);
    html += this._actionBar(entry);
    return html;
  },

  _claimsLoadNote() {
    if (!Edit.reconciliationFailed) return '';
    const cause = Edit.reconciliationError ? ` (${esc(Edit.reconciliationError)})` : '';
    return `<p class="field-error" role="status">The authority decisions and contested claims
      could not be loaded${cause}. Open claims on this entry are not shown.</p>`;
  },

  /** Edition claims whose publication is not among the rendered blocks. */
  _unplacedEditionClaims(entry, state) {
    const claims = Edit.editionClaimsFor(entry) || [];
    if (state.status !== 'ready') return claims;
    return claims.filter(claim => this._claimPublicationIndex(claim, state.publications) === -1);
  },

  /**
   * The fields of the card, by the state of the publication layer.
   *
   * With the layer every fact belongs to the publication it was written
   * under. Without it the flat projection answers with one value per field,
   * which the note beside it says. A failed load keeps the card on the flat
   * fields rather than leaving it empty.
   */
  _publicationView(entry, state) {
    if (state.status === 'ready') {
      // The rows of the page precede the publications, because they hold for
      // every one of them.
      const placed = this._pageFlagPlacement(entry, state.publications);
      return this._pageFieldsBlock(entry, placed.page, state.publications)
        + this._publicationBlocks(entry, state, placed.byPublication);
    }
    if (state.status === 'failed') {
      return this._publicationLoadNote(state) + this._fieldBlock(entry);
    }
    if (state.status === 'loading' || state.status === 'idle') {
      return this._publicationLoadNote(state);
    }
    return this._fieldBlock(entry);
  },

  /** The publications alone, as the edit layout shows them beside its table. */
  _publicationBlocks(entry, state, pageFlags) {
    const pubs = state.publications;
    const several = pubs.length > 1;
    // Under a filter that selects some publications of the page and not
    // others, the selected ones say so; a filter all of them answer marks
    // nothing.
    const matches = pubs.map(pub =>
      typeof App.publicationMatches === 'function' ? App.publicationMatches(pub) : null);
    const subset = matches.includes(true) && matches.includes(false);
    const claims = Edit.editionClaimsFor(entry) || [];
    return pubs.map((pub, i) => this._publicationSection(pub, entry, i, several, {
      match: subset && matches[i] === true,
      flags: (pageFlags && pageFlags.get(i)) || {},
      claims: claims.filter(claim => this._claimPublicationIndex(claim, pubs) === i),
    })).join('') + this._nameVariantsBlock(entry, state);
  },

  /** What the card says while the page file is on its way, and if it fails. */
  _publicationLoadNote(state) {
    if (state.status === 'loading' || state.status === 'idle') {
      return '<p class="field-loading" role="status">Loading the publications of this page…</p>';
    }
    if (state.status === 'failed') {
      return `<p class="field-error" role="status">The publications of this page could not be
        loaded (${esc(state.error)}). The fields below are the flat projection of the source
        page.</p>`;
    }
    return '';
  },

  /**
   * The name of one publication inside its page: the tail of its identifier,
   * or its position where the record carries none. The route, the citation
   * key and the section anchor all read it.
   */
  publicationSlug(entry, pub, index) {
    const id = pub && pub.id ? String(pub.id) : '';
    const tail = id.slice(id.lastIndexOf('/') + 1);
    return tail || `${entry.sourcePageId}-${index + 1}`;
  },

  publicationAnchor(entry, slug) {
    return `publication-${entry.sourcePageId}-${String(slug).replace(/[^A-Za-z0-9-]+/g, '-')}`;
  },

  /** One publication, headed by the year and what distinguishes it. */
  _publicationSection(pub, entry, index, several, extra = {}) {
    const rows = this._publicationRows(pub, entry, extra.flags || {}, index);
    const slug = this.publicationSlug(entry, pub, index);
    const classes = ['detail-section', 'publication'];
    if (extra.match) classes.push('publication-match');
    if (App.state.publicationId === slug) classes.push('publication-target');
    const match = extra.match
      ? ' <span class="publication-match-label">matches the filter</span>'
      : '';
    const claims = (extra.claims || []).map(claim => this._editionClaimArticle(claim)).join('');
    const head = this._headingValue(pub, entry, index);
    return `<section class="${classes.join(' ')}" id="${this.publicationAnchor(entry, slug)}"
      tabindex="-1" aria-label="Publication ${index + 1}">
      <h3 class="publication-heading"><span data-key="id" title="${esc(pub.id || '')}">${head.html}${
        this._editionStatus(pub)}${match}</span>${
        several ? this._publicationActions(entry, index) : ''}</h3>${head.slot}
      <div class="meta-table">${rows.join('')}</div>
      ${this._reviewFlags(pub)}
      ${claims}
    </section>`;
  },

  // A released title has its own evidence even when the page uses the same wording.
  _showPublicationTitle(pub, entry) {
    return pub.title && (pub.title !== entry.title || pub.provenance?.title === 'editor');
  },

  /** The publication label keeps each independently located value tied to its own passage. */
  _headingValue(pub, entry, index) {
    const key = pub.editionStatement ? 'editionStatement'
      : (this._showPublicationTitle(pub, entry) ? 'title' : 'year');
    const part = (field, label, text, ctx, display = text) => {
      const r = this._rowModel(label, [{ html: esc(display), text, label: ctx ? undefined : label, ctx }], field, entry,
        { pub, scope: `pub${index}-head` });
      const value = r.values[0];
      return { html: `<span class="rc-head-value" data-provenance-for="${esc(field)}">${
        RecordCard.valueHtml(r, value, 0)}</span>`, slot: RecordCard._slot(r, value, 0) };
    };
    const source = entry.fullBibliographicEntry || '';
    const located = (field, text) => {
      const span = this._evidenceFor(field, entry, { pub, text });
      return span && Number.isInteger(span.textStart) && Number.isInteger(span.textEnd)
        && span.textStart >= 0 && span.textEnd > span.textStart && span.textEnd <= source.length
        && this._loose(source.slice(span.textStart, span.textEnd)) === this._loose(text) ? span : null;
    };
    if (key === 'title') {
      const year = pub.yearRaw || pub.year;
      const titleSpan = located('title', pub.title);
      const yearSpan = year == null ? null : located('year', year);
      if ((titleSpan && yearSpan) || pub.provenance?.title === 'editor') {
        const titlePart = part('title', 'Title', pub.title);
        if (year == null) return { html: `Undated, ${titlePart.html}`, slot: titlePart.slot };
        const yearPart = part('year', 'Year of publication', String(year));
        const rawSpan = pub.yearRaw && located('yearRaw', pub.yearRaw);
        const sharedYear = rawSpan && yearSpan && rawSpan.textStart === yearSpan.textStart && rawSpan.textEnd === yearSpan.textEnd
          && pub.provenance?.yearRaw === pub.provenance?.year;
        const yearHtml = sharedYear ? `<span data-provenance-for="yearRaw">${yearPart.html}</span>` : yearPart.html;
        return { html: `${yearHtml}, ${titlePart.html}`, slot: yearPart.slot + titlePart.slot };
      }
    }
    const parts = { editionStatement: 'year and edition statement', title: 'year and title' };
    const label = this.publicationLabel(pub, entry);
    const heading = part(key, label, label, { derivedFrom: parts[key] });
    // Keep each edition's own title passage accessible without repeating the page heading.
    if (pub.title && !this._showPublicationTitle(pub, entry) && located('title', pub.title)) {
      const title = part('title', 'Title', pub.title, null, 'Title source');
      heading.html += '&ensp;' + title.html;
      heading.slot += title.slot;
    }
    return heading;
  },

  /**
   * Whether the edition graph holds this publication as a reviewed edition
   * or as a proposal. Records built before the graph carried it say nothing.
   */
  _editionStatus(pub) {
    const labels = { confirmed: 'Edition confirmed', proposed: 'Edition proposed',
      contested: 'Edition contested' };
    const label = labels[pub.reviewStatus];
    if (!label) return '';
    // An edition the agentic sample reviewed says so: its disposition is a
    // proposal by LLM agents, which no person has checked.
    const agents = pub.reviewProducer === 'llm-agent';
    const tip = [pub.editionId ? `Edition ${pub.editionId}.` : '',
      agents ? `The agentic sample review proposed "${pub.reviewDecision}"; no person has checked it.` : '']
      .filter(Boolean).join(' ');
    const edTail = pub.editionId
      ? ` <span class="field-sub">(<span class="visually-hidden">klawiter:edition/</span>${esc(String(pub.editionId).replace(/^klawiter:edition\//, ''))})</span>`
      : '';
    return ` <span class="publication-status publication-status-${esc(pub.reviewStatus)}"${
      this.help(label, tip)}>${esc(label.replace('Edition ', 'edition '))}${edTail}${
      agents ? `<span class="decision-producer">, LLM agent review (${esc(pub.reviewDecision || '')}), no person</span>` : ''}</span>`;
  },

  // A citation of a page with several publications has to say which one it
  // describes, so each block carries its own two exports, in its heading row
  // where they read as an addition to that publication rather than as a bar.
  _publicationActions(entry, index) {
    const pid = entry.sourcePageId;
    const attrs = `data-pid="${pid}" data-index="${index}"`;
    return `<span class="publication-actions">
      <button class="cite-link" data-export="bibtex" ${attrs}
        title="Export this publication as BibTeX">BibTeX</button>
      <button class="cite-link" data-export="ris" ${attrs}
        title="Export this publication as RIS">RIS</button>
    </span>`;
  },

  /** Year and what distinguishes the publication, as plain text. */
  publicationLabel(pub, entry) {
    const year = pub.yearRaw || pub.year;
    const label = year == null ? 'Undated' : String(year);
    if (pub.editionStatement) return `${label}, ${pub.editionStatement}`;
    if (this._showPublicationTitle(pub, entry)) return `${label}, ${pub.title}`;
    return label;
  },

  ROLE_LABELS: { author: 'Author', translator: 'Translator', editor: 'Editor',
                 illustrator: 'Illustrator', contributor: 'Contributor' },

  // A page-level flag names a field of the flat record; a publication shows
  // that value under a row of its own name.
  FLAG_ROWS: { translator: 'credits', publisher: 'publisher', location: 'places' },

  /**
   * Where each page-level review flag stands on a card with publications: at
   * the row of the first publication carrying the flagged value, or in the
   * page fields where none does.
   */
  _pageFlagPlacement(entry, publications) {
    const byPublication = new Map();
    const page = [];
    for (const flag of Array.isArray(entry.reviewFlags) ? entry.reviewFlags : []) {
      const value = flag.field ? entry[flag.field] : null;
      const at = value == null ? -1 : publications.findIndex(pub => {
        if (flag.field === 'publisher') return pub.publisher === value;
        if (flag.field === 'location') return (pub.places || []).includes(value);
        if (flag.field === 'translator') {
          const credits = (pub.credits || []).concat(
            ...(pub.contributions || []).map(item => item.credits || []));
          return credits.some(credit => credit.name === value);
        }
        return false;
      });
      const row = this.FLAG_ROWS[flag.field];
      if (at === -1 || !row) { page.push(flag); continue; }
      const rows = byPublication.get(at) || {};
      (rows[row] = rows[row] || []).push(flag);
      byPublication.set(at, rows);
    }
    return { byPublication, page };
  },

  _publicationRows(pub, entry, flags = {}, index = 0) {
    const rows = [];
    const prov = pub.provenance || {};
    const shown = new Set();
    const opts = { pub, scope: `pub${index}` };
    const put = (label, value, fieldName, more = {}) => {
      if (!value || (Array.isArray(value) && !value.length)) return;
      rows.push(this.row(label, value, fieldName, entry, prov, null, null, Object.assign({}, opts, more)));
      if (flags[fieldName]) rows.push(this._reviewFlags({ reviewFlags: flags[fieldName] }));
      shown.add(fieldName);
    };

    // The title stands as a row wherever the heading did not already take it.
    if (this._showPublicationTitle(pub, entry) && pub.editionStatement) {
      put('Title', `<span${titleAttrs(pub, pub.title)}>${esc(pub.title)}</span>`, 'title', { text: pub.title });
    }
    put('Language', this._languageValue(pub), 'language',
      { text: pub.language || pub.languageCode, separator: ' ' });

    // The imprint line in the wording of the source; the place and publisher
    // rows below are read from it and keep their authority links and marks.
    if (pub.imprint) put('Imprint (as in source)', esc(pub.imprint), 'imprint', { text: pub.imprint });
    // A joint imprint pairs each publisher with its own place, so the pairs
    // stand together instead of a place list beside the first publisher.
    const imprints = Array.isArray(pub.imprints) ? pub.imprints : [];
    if (imprints.length > 1) {
      put('Imprint', imprints.map(pair => ({
        html: [pair.publisher ? esc(pair.publisher) : '',
          pair.place ? this._placeHtml(entry, pair.place) : ''].filter(Boolean).join(', '),
        text: [pair.publisher, pair.place].filter(Boolean).join(', '),
        ctx: { placeValue: pair.place, contestedValue: pair.place },
      })), 'imprints', { separator: ' / ' });
    } else {
      const places = Array.isArray(pub.places) ? pub.places : [];
      put('Place of publication', this._placeValues(entry, places, 'places'), 'places');
      put('Publisher', pub.publisher ? esc(pub.publisher) : '', 'publisher', { text: pub.publisher });
    }
    put('Extent (as in source)', this._publicationExtent(pub), 'extent',
      { text: pub.extent && (pub.extent.raw || (pub.extent.numbered != null ? `${pub.extent.numbered} pp.` : '')) });
    put('Credits', this._creditValues(pub.credits), 'credits', { layout: 'lines' });
    put('Contents', this._contributionValues(pub.contributions), 'contributions',
      { layout: 'ol', listClass: 'detail-list-numbered contribution-list' });
    put('Published in', this._containerValue(pub.container), 'container');
    put('Online', this._onlineValue(pub.online), 'online', { text: pub.online && pub.online.url });
    put('Series', this._seriesValue(pub), 'series');
    put('Note', pub.note ? esc(pub.note) : '', 'note', { text: pub.note });
    const passage = this._passageValue(pub, entry);
    if (passage) put('Passage', [passage], 'sourceSlice');
    // A translator credited under a contribution has no Credits row of its own.
    for (const [fieldName, list] of Object.entries(flags)) {
      if (!shown.has(fieldName)) rows.push(this._reviewFlags({ reviewFlags: list }));
    }
    return rows;
  },

  // The language name stands with its registered subtag beside it.
  _languageValue(fields) {
    const codeEvidence = fields.valueSpans || fields.fieldEvidence;
    const evidence = this._evidenceList(codeEvidence && codeEvidence.languageCode).find(ev =>
      ev.derivation === 'language-code' && ev.value === fields.languageCode && ev.derivedFrom);
    if (evidence) {
      const code = esc(fields.languageCode);
      const displayedCode = fields.language ? `(${code})` : code;
      const values = [{ key: 'languageCode', label: 'Language code',
        html: `<span class="field-sub" title="Registered language subtag ${code}">${displayedCode}</span>`,
        text: fields.languageCode, ctx: { derivedFrom: evidence.derivedFrom, index: 0, count: 1 } }];
      if (fields.language) values.unshift({ html: `<span>${esc(fields.language)}</span>`, text: fields.language });
      return values;
    }
    if (!fields.language) {
      return fields.languageCode ? `<span class="field-sub">${esc(fields.languageCode)}</span>` : '';
    }
    const code = fields.languageCode
      ? ` <span class="field-sub" title="Registered language subtag ${esc(fields.languageCode)}">(${esc(fields.languageCode)})</span>`
      : '';
    return `<span>${esc(fields.language)}</span>${code}`;
  },

  _publicationExtent(pub) {
    const extent = pub.extent;
    if (!extent) return '';
    if (!extent.raw) return extent.numbered == null ? '' : `<span>${extent.numbered} pp.</span>`;
    const parts = [];
    const plain = extent.raw.replace(/\s+/g, '') === `${extent.numbered}p.`;
    if (!plain && extent.numbered != null) parts.push(`${extent.numbered} numbered`);
    if (extent.unnumbered != null) parts.push(`${extent.unnumbered} unnumbered`);
    const detail = parts.length
      ? ` <span class="field-sub" title="Components of the source notation">${parts.join(', ')}</span>`
      : '';
    return esc(extent.raw) + detail;
  },

  // Roles come from the closed vocabulary of the record. What the source
  // phrase says beyond the role stands visibly beside the name, because a
  // phone shows no tooltip and "Verses translated by" is not "Translated by".
  _creditsList(credits) {
    if (!credits || !credits.length) return '';
    return credits.map(credit => this._creditHtml(credit)).join('<br>');
  },

  _creditHtml(credit) {
    const role = credit.role
      ? `<span class="credit-role">${esc(this.ROLE_LABELS[credit.role] || credit.role)}</span> `
      : '';
    const label = credit.creditLabel ? ` title="${esc(credit.creditLabel)}"` : '';
    return `${role}<span class="credit-name"${label}>${esc(credit.name)}</span>`
      + this._creditQualifier(credit);
  },

  /** The credits of a publication as row values, one chain per credited name. */
  _creditValues(credits) {
    return (credits || []).map(credit => ({ html: this._creditHtml(credit), text: credit.name,
      ctx: { reason: credit.creditLabel ? `credited as "${credit.creditLabel}"` : '' } }));
  },

  // The verb the role name generalizes away, per role of the vocabulary. A
  // contributor has no such verb, so its phrase stands whole.
  ROLE_VERBS: { translator: 'translated', editor: 'edited', illustrator: 'illustrated' },

  /**
   * What the credit phrase of the source says beyond the plain role.
   *
   * The phrase reads "<Role> by" wherever it adds nothing, and that case
   * yields an empty qualifier. Otherwise the role verb and the closing "by"
   * are dropped and the remainder stands after the name; the full phrase
   * stays in the tooltip of the name. A capital further along marks a name
   * the source spells that way, so the opening word keeps its case there.
   */
  _creditQualifier(credit) {
    if (!credit.creditLabel) return '';
    const verb = this.ROLE_VERBS[credit.role];
    let rest = String(credit.creditLabel).replace(/\s*\bby\s*$/i, '');
    if (verb) rest = rest.replace(new RegExp(`(^|\\s)${verb}(?=\\s|$)`, 'i'), '$1');
    rest = rest.replace(/\s+/g, ' ').replace(/^and\s+/i, '').replace(/\s+and$/i, '').trim();
    if (!rest) return '';
    const shown = /\s[A-Z]/.test(rest) ? rest : rest[0].toLowerCase() + rest.slice(1);
    return ` <span class="field-sub">(${esc(shown)})</span>`;
  },

  /** The contents of a publication as row values, one chain per contained text. */
  _contributionValues(contributions) {
    return (contributions || []).map(item => {
      const title = item.title ? `<span class="content-item-title">${esc(item.title)}</span>` : '';
      const pages = item.pages ? ` <span class="content-item-pages">${esc(item.pages)}</span>` : '';
      const credits = this._creditsList(item.credits);
      // The note repeats the credits wherever both are read from the same
      // bracket, so it stands in only where it carries the roles alone.
      const note = (!item.credits || !item.credits.length) && item.note
        ? ` <span class="field-sub">${esc(item.note)}</span>`
        : '';
      return { html: `${title}${pages}${credits ? ` ${credits}` : ''}${note}`,
        text: [item.title, item.pages].filter(Boolean).join(' ') || item.note || '' };
    });
  },

  _containerValue(container) {
    if (!container) return '';
    const parts = [];
    if (container.title) parts.push(esc(container.title));
    if (container.authors) parts.push(`by ${container.authors.map(esc).join(' and ')}`);
    if (container.place) parts.push(esc(container.place));
    if (container.issue) parts.push(`issue ${esc(container.issue)}`);
    if (container.pages) parts.push(`pp. ${esc(container.pages)}`);
    if (container.columns) parts.push(`cols. ${esc(container.columns)}`);
    return parts.join(', ');
  },

  _onlineValue(online) {
    if (!online || !online.url) return '';
    const note = online.note ? ` <span class="field-sub">${esc(online.note)}</span>` : '';
    return `<a href="${esc(online.url)}" target="_blank" rel="noopener">${esc(online.url)}</a>${note}`;
  },

  _seriesValue(pub) {
    if (!pub.series) return '';
    const volume = pub.seriesVolume
      && !String(pub.series).trim().endsWith(String(pub.seriesVolume))
      ? ` <span class="field-sub">volume ${esc(pub.seriesVolume)}</span>`
      : '';
    // The gloss is the compiler's rendering of the series title.
    const gloss = pub.seriesGloss
      ? ` <span class="field-sub" title="Gloss of the series title in the source">(${esc(pub.seriesGloss)})</span>`
      : '';
    return esc(pub.series) + gloss + volume;
  },

  /**
   * Where a publication was read from, as a value of its own. A block that
   * occurs twice in the raw text has no displayed-text offsets, and says so
   * with its raw offsets and checksum instead of being left out.
   */
  _passageValue(pub, entry) {
    const slice = pub.sourceSlice;
    if (!slice) return null;
    const shown = Number.isInteger(slice.textStart) && Number.isInteger(slice.textEnd);
    const raw = Number.isInteger(slice.start) && Number.isInteger(slice.end)
      ? `raw characters ${slice.start}–${slice.end}` : '';
    const words = shown
      ? `characters ${slice.textStart}–${slice.textEnd} of the source text`
      : ['not located in the displayed text', raw].filter(Boolean).join('; ');
    const text = entry.fullBibliographicEntry || '';
    const passage = shown && slice.textEnd <= text.length
      ? { textStart: slice.textStart, textEnd: slice.textEnd }
      : { gap: 'not-located', reason: raw ? `${raw} of the wiki markup` : '' };
    return { html: `<span class="field-sub">${esc(words)}</span>${
      slice.sha256 ? ` ${this._checksum(slice.sha256)}` : ''}`, text: words, ctx: { passage } };
  },

  // What the extraction rules leave open on this publication, in the words of
  // the record. A hint for review, never a claim that the value is wrong.
  _reviewFlags(pub) {
    const flags = pub.reviewFlags || [];
    if (!flags.length) return '';
    return flags.map(flag =>
      `<p class="review-flag" role="note"${this.help('Open for review', `Flag ${flag.code}.`)}><span
        class="review-flag-label">Open for review</span> ${esc(flag.detail || flag.code)}</p>`
    ).join('');
  },

  // A spelling in the source that stands close to a credited name. Both stay,
  // and no identity between them is asserted.
  _nameVariantsBlock(entry, state) {
    const variants = (entry.nameVariants && entry.nameVariants.length
      ? entry.nameVariants
      : state.nameVariants) || [];
    if (!variants.length) return '';
    const rows = variants.map((variant, i) => this.row('Name variant',
      `<span class="variant-name">${esc(variant.name)}</span>
       <span class="field-sub">beside ${esc(variant.variantOf)}, ${esc(variant.status)}</span>
       <span class="variant-context">${esc(variant.sourceContext)}</span>`, 'nameVariants', entry,
    null, null, null, { text: variant.name, scope: `nv${i}` }));
    return `<section class="detail-section name-variants" aria-label="Name variants in source">
      <h3 class="detail-section-heading">Name variants in source</h3>
      <div class="meta-table">${rows.join('')}</div>
    </section>`;
  },

  /** The fields that belong to the source page rather than to a publication. */
  _pageFieldsBlock(entry, flags, publications) {
    const rows = this._pageRows(entry, entry, publications);
    if (flags && flags.length) rows.push(this._reviewFlags({ reviewFlags: flags }));
    if (!rows.length) return '';
    return `<div class="meta-table detail-fields" role="group"
      aria-label="Source page fields">${rows.join('')}</div>`;
  },

  /**
   * The bibliographic fields of the flat record, each named, each value once.
   *
   * This is the projection a page without a publication layer answers with.
   */
  _fieldBlock(entry) {
    const rows = this._fieldRows(entry, entry);
    if (!rows.length) return '';
    return `<section class="detail-section detail-fields" aria-label="Bibliographic fields">
      ${this._multiPublicationNote(entry)}
      <div class="meta-table">${rows.join('')}</div>
    </section>`;
  },

  _fieldRows(fields, entry) {
    const rows = [];
    const put = (label, value, fieldName, opts) => {
      if (value && (!Array.isArray(value) || value.length)) {
        rows.push(this.row(label, value, fieldName, entry, null, null, null, opts));
      }
    };
    // A field the provenance layer tracks is shown even when it holds nothing,
    // because "missing" is a recorded state of the record and part of what a
    // reader checks, and a gap the binding rule made reads apart from it. No
    // placeholder stands in for the absent value.
    // A page-level review flag stands under the row of the field it names.
    const pageFlags = Array.isArray(entry.reviewFlags) ? entry.reviewFlags : [];
    const tracked = (label, fieldName, value, opts) => {
      const prov = entry._provenance && entry._provenance[fieldName];
      const rule = prov === 'rule-gap' ? this._gapRule(entry, fieldName) : '';
      if (value && (!Array.isArray(value) || value.length)) {
        // The places of the page stand while the binding rule left the one
        // place of the record empty; that gap is said at them.
        const note = prov === 'rule-gap' ? `Single value not recorded, gap by rule${rule
          ? ` <span class="field-sub" data-key="ruleGaps">${esc(rule)}</span>` : ''}` : '';
        put(label, value, fieldName, Object.assign({ noteHtml: note }, opts));
      } else if (prov === 'missing') {
        put(label, '<span class="missing-value">Not recorded</span>', fieldName,
          { text: 'not recorded', empty: true });
      } else if (prov === 'rule-gap') {
        put(label, `<span class="missing-value">Not recorded, gap by rule</span>${rule
          ? ` <span class="field-sub" data-key="ruleGaps">${esc(rule)}</span>` : ''}`, fieldName,
        { text: 'not recorded' });
      }
      const flags = pageFlags.filter(flag => flag.field === fieldName);
      if (flags.length) rows.push(this._reviewFlags({ reviewFlags: flags }));
    };

    if (fields.originalTitle && fields.originalTitle !== fields.title) {
      put('Original title',
        `<span${titleAttrs(entry, fields.originalTitle)}>${esc(fields.originalTitle)}</span>`,
        'originalTitle', { text: fields.originalTitle });
    }
    put('Year of publication', fields.year ? String(fields.year) : '', 'year');
    put('Language', this._languageValue(fields), 'language',
      { text: fields.language || fields.languageCode, separator: ' ' });

    const places = [...new Set([
      ...(Array.isArray(fields.allLocations) ? fields.allLocations : []),
      ...(fields.location ? [fields.location] : []),
    ])];
    tracked('Place of publication', 'location', this._placeValues(entry, places, 'location'));

    tracked('Publisher', 'publisher', fields.publisher ? esc(fields.publisher) : '', { text: fields.publisher });

    const extent = this._extentValue(fields, entry);
    tracked(extent.label, 'pageCount', extent.html, { text: extent.text });

    tracked('Translator', 'translator', fields.translator ? esc(fields.translator) : '', { text: fields.translator });

    put('Contents', this._contentValues(fields.contentItems), 'contentItems',
      { layout: 'ol', listClass: 'detail-list-numbered detail-contents' });
    return rows.concat(this._pageRows(fields, entry));
  },

  /** Rows the source page carries whether or not it documents publications. */
  _pageRows(fields, entry, publications) {
    const rows = [];
    const put = (label, value, fieldName, opts) => {
      if (value && (!Array.isArray(value) || value.length)) {
        rows.push(this.row(label, value, fieldName, entry, null, null, null, opts));
      }
    };

    if (Array.isArray(publications) && publications.length) {
      // A flat value no publication carries is the first match of the page,
      // and says so where it stands.
      const firstMatch = { note: 'first match on the page, carried by no publication',
        reason: 'first match of the page projection, carried by no publication' };
      if (fields.originalTitle && fields.originalTitle !== fields.title) {
        put('Original title',
          `<span${titleAttrs(entry, fields.originalTitle)}>${esc(fields.originalTitle)}</span>`,
          'originalTitle', { text: fields.originalTitle });
      }
      const pubPlaces = new Set(publications.flatMap(p => {
        const imps = Array.isArray(p.imprints) && p.imprints.length > 1
          ? p.imprints.map(i => i.place).filter(Boolean)
          : (p.places || []);
        return imps.concat(p.container && p.container.place ? [p.container.place] : []);
      }));
      const allPlaces = [...new Set([
        ...(fields.location ? [fields.location] : []),
        ...(Array.isArray(fields.allLocations) ? fields.allLocations : []),
      ])];
      if (allPlaces.some(pl => !pubPlaces.has(pl)) || (fields.locationSameAs && (!fields.location || !pubPlaces.has(fields.location)))) {
        put('Places in source', this._placeValues(entry, allPlaces, 'location'), 'location');
      }
      const pubPublishers = new Set(publications.flatMap(p =>
        (p.publisher ? [p.publisher] : []).concat((p.imprints || []).map(i => i.publisher).filter(Boolean))));
      if (fields.publisher && !pubPublishers.has(fields.publisher)) {
        put('Publisher', esc(fields.publisher), 'publisher', Object.assign({ text: fields.publisher }, firstMatch));
      }
      const pubLangCodes = new Set(publications.map(p => p.languageCode).filter(Boolean));
      const pubLangs = new Set(publications.map(p => p.language).filter(Boolean));
      if ((fields.language && !pubLangs.has(fields.language)) || (fields.languageCode && !pubLangCodes.has(fields.languageCode))) {
        put('Language', this._languageValue(fields), 'language',
          Object.assign({ text: fields.language || fields.languageCode, separator: ' ' }, firstMatch));
      }
      const pubCredits = new Set(publications.flatMap(p =>
        (p.credits || []).concat(...(p.contributions || []).map(c => c.credits || [])).map(k => k.name)));
      if (fields.translator && !pubCredits.has(fields.translator)) {
        put('Translator', esc(fields.translator), 'translator', Object.assign({ text: fields.translator }, firstMatch));
      }
      if (fields.contentItems && fields.contentItems.length) {
        const pubText = publications.flatMap(p =>
          (p.contributions || []).flatMap(c => [c.title, c.pages, c.note, ...(c.credits || []).map(k => k.name)]))
          .filter(Boolean).join(' ');
        if (fields.contentItems.some(item => !pubText.includes(item))) {
          put('Contents', this._contentValues(fields.contentItems), 'contentItems', Object.assign(
            { layout: 'ol', listClass: 'detail-list-numbered detail-contents' }, firstMatch));
        }
      }
    }

    if (fields.timePeriod) {
      const periodLabel = (typeof PERIOD_LABELS !== 'undefined' && PERIOD_LABELS[fields.timePeriod])
        || fields.timePeriod;
      put('Period', esc(periodLabel), 'timePeriod', { text: periodLabel, derivedFrom: 'the year of publication' });
    }
    if (Array.isArray(fields.allYears) && fields.allYears.length > 1) {
      put('Years in source', fields.allYears.map(y => ({ html: esc(String(y)), text: String(y) })), 'allYears');
    }
    if (fields.reprints && fields.reprints.length) {
      put('Reprints', fields.reprints.map(r => ({ html: esc(r), text: r })), 'reprints',
        { layout: 'ul', listClass: 'detail-list' });
    }
    if (fields.translations && fields.translations.length) {
      put('Translations', fields.translations.map(t => ({ html: esc(t), text: t })), 'translations',
        { layout: 'ul', listClass: 'detail-list' });
    }
    (Array.isArray(fields.translationStatements) ? fields.translationStatements : []).forEach((st, i) => {
      rows.push(this._translationRow(st, i, entry));
    });
    if (fields.seeAlso && fields.seeAlso.length) {
      put('See also', fields.seeAlso.map(ref => ({ html: this.makeLink(ref), text: ref })), 'seeAlso');
    }
    if (fields.printAddressCitations && fields.printAddressCitations.length) {
      // The addresses stand side by side; the passage they were read from is
      // marked in the source beside them, so the row does not repeat it.
      const cites = fields.printAddressCitations.map(c => {
        const addr = esc(c.printAddress || '');
        const href = typeof Records !== 'undefined' ? Records.printCitationHref(c) : '';
        const link = href ? `<a href="${esc(href)}"><code>${addr}</code></a>` : `<code>${addr}</code>`;
        return { html: link, text: c.printAddress || '' };
      });
      put('Print citations', cites, 'printAddressCitations', { separator: ' ' });
    }
    if (fields.categories && fields.categories.length) {
      put('Categories', fields.categories.map(c => ({
        html: `<a href="#category=${encodeURIComponent(c)}">${esc(c)}</a>`, text: c })), 'categories');
    }
    if (fields.wikiPageKind) {
      const rule = fields.wikiPageKindRule
        ? ` <span class="field-sub" data-key="wikiPageKindRule">(${esc(fields.wikiPageKindRule)})</span>`
        : '';
      // Each piece of evidence names the source field it was read from and its value.
      const evidenceSource = { categories: 'category', sourceText: 'source text', pageTitle: 'page title' };
      const evidence = Array.isArray(fields.wikiPageKindEvidence) ? fields.wikiPageKindEvidence : [];
      const ev = evidence.length
        ? ` <span class="field-sub" data-key="wikiPageKindEvidence">from ${evidence.map(x =>
          `${esc(evidenceSource[x.sourceField] || x.sourceField)} “${esc(x.sourceValue)}”`).join(', ')}</span>`
        : '';
      put('Page classification', `<span data-key="wikiPageKind">${esc(fields.wikiPageKind)}</span>${rule}${ev}`,
        'wikiPageKind', { text: fields.wikiPageKind,
          derivedFrom: evidence.length ? 'the page evidence named beside it' : 'the page' });
    }
    return rows;
  },

  /**
   * One translation statement as a row: what the record reads from one
   * translation line, with its own chain. Its recorded spans address the raw
   * wiki text, so only display-text offsets locate it in the source shown.
   */
  _translationRow(st, i, entry) {
    const year = st.yearRaw || st.year;
    const parts = [st.title || st.container, st.publisher, st.place, year].filter(v => v != null && v !== '');
    const lead = st.language || st.languageCode || '';
    const text = `${lead}${lead && parts.length ? ': ' : ''}${parts.join(', ')}`;
    const translator = st.translator ? ` <span class="field-sub">translated by ${esc(st.translator)}</span>` : '';
    const slice = st.sourceSlice;
    const passage = Number.isInteger(st.textStart) && Number.isInteger(st.textEnd)
      ? { textStart: st.textStart, textEnd: st.textEnd }
      : { gap: 'not-located', reason: slice && Number.isInteger(slice.start)
        ? `raw wiki text characters ${slice.start}–${slice.end}, not mapped to the displayed text` : '' };
    return this.row('Translation', [{ html: `${esc(text)}${translator}`, text }],
      'translationStatements', entry, null, null, null,
      { scope: `ts${i}`, statement: st, statementIndex: i, passage });
  },

  /**
   * Extent as the source spells it, with the record's number beside it.
   *
   * The token is anchored on the numbered extent the record holds, so this
   * quotes the source instead of parsing a second value out of it. Without a
   * match the number stands alone and the label says it is the numbered one.
   */
  _extentValue(fields, entry) {
    const n = parseInt(fields.pageCount, 10);
    if (!Number.isFinite(n)) return { label: 'Extent', html: '' };
    const text = entry.fullBibliographicEntry;
    const match = text
      ? new RegExp(`(?<![\\w/])(?:(?:[ivxlcdm]+|[IVXLCDM]+|\\(?\\d+\\)?)/)*${n}(?:\\s*/\\s*\\(\\d+\\))?\\s*pp?\\.`).exec(text)
      : null;
    if (!match) return { label: 'Extent (numbered)', html: `<span>${n} pp.</span>`, text: `${n} pp.` };
    const numbered = match[0].replace(/\s+/g, '') === `${n}p.`
      ? ''
      : ` <span class="field-sub" title="Numbered extent held by the record">${n} pp.</span>`;
    return { label: 'Extent (as in source)', html: esc(match[0]) + numbered, text: match[0] };
  },

  /**
   * Marker for a source page holding more than one publication.
   *
   * Read from what the record carries, several dated blocks or categories in
   * several languages. The flat projection takes the first match per field,
   * so a single unnamed triade there would describe no real publication.
   */
  _multiPublicationNote(entry) {
    const years = Array.isArray(entry.allYears) ? entry.allYears.length : 0;
    const languages = new Set((entry.categories || [])
      .map(c => /\(([^)]+)\)\s*$/.exec(c))
      .filter(Boolean)
      .map(m => m[1]));
    if (years < 2 && languages.size < 2) return '';
    return `<p class="field-note">This source page carries more than one publication, and every
      field below is the first match in the source text.</p>`;
  },

  /**
   * The Klawiter entry, with the identifiers of that source text at it.
   *
   * Page, text and blob identify this source record rather than the card, so
   * they stand with it instead of in a card foot. Addresses printed in the
   * source stay reachable.
   */
  _sourceBlock(entry, open, state) {
    if (!entry.fullBibliographicEntry) {
      const prov = this._provenanceLine(entry);
      return prov
        ? `<details class="detail-source-details" open><summary>Source record identifiers</summary>${prov}</details>`
        : '';
    }
    const publications = state && state.status === 'ready' ? state.publications : null;
    return `<details class="detail-source-details"${open ? ' open' : ''}>
      <summary>Full bibliographic entry (Klawiter source)</summary>
      <div class="detail-bibentry">${this._sourceBody(entry.fullBibliographicEntry, publications, entry)}</div>
      ${this._provenanceLine(entry)}
    </details>`;
  },

  /** The source beside the values on the permalink route, always open. */
  _sourceAside(entry, state) {
    const publications = state && state.status === 'ready' ? state.publications : null;
    return `<section class="rc-source detail-source-aside" aria-label="Klawiter source">
      <h3 class="rc-group-heading">Klawiter source</h3>
      <div class="detail-bibentry">${this._sourceBody(entry.fullBibliographicEntry, publications, entry)}</div>
      ${this._provenanceLine(entry)}
    </section>`;
  },

  /**
   * The source text, with the block each publication was read from marked.
   *
   * Only `textStart` and `textEnd` are used, the offsets into the text the
   * card shows; the segmentation offsets beside them address the raw source
   * and would mark the wrong passage. A slice without them, or one that
   * leaves the order or the bounds of the text, marks nothing.
   */
  _sourceBody(text, publications, entry) {
    const marks = (publications || [])
      .filter(pub => pub.sourceSlice
        && Number.isInteger(pub.sourceSlice.textStart) && Number.isInteger(pub.sourceSlice.textEnd))
      .map(pub => ({ start: pub.sourceSlice.textStart, end: pub.sourceSlice.textEnd, kind: 'block',
        label: entry ? this.publicationLabel(pub, entry) : '' }));
    // The value passages the card located through recorded offsets.
    const scope = this._chainScope;
    if (scope && scope.marks) marks.push(...scope.marks);
    return RecordCard.sourceBody(text, marks, linkifyEsc);
  },

  // Split a trailing page reference off a contents item for aligned display,
  // with the space a contribution keeps between its title and its pages. A
  // title that is itself an entry becomes a link to that entry.
  _contentItem(text) {
    const m = /^(.*?)[,.]?\s*(pp?\.\s*[\d\s()\/\-–.]+[a-z]?)\s*$/i.exec(text);
    if (m && m[1]) {
      return `<span class="content-item-title">${this._contentTitle(m[1])}</span> <span class="content-item-pages">${esc(m[2])}</span>`;
    }
    return this._contentTitle(text);
  },

  /** The contents items of the flat record as row values, one chain per item. */
  _contentValues(items) {
    return (items || []).map(item => ({ html: this._contentItem(item), text: item }));
  },

  _contentTitle(title) {
    const pid = App.titleMap && App.titleMap.get(title.trim());
    return pid ? `<a href="#entry=${pid}">${esc(title)}</a>` : this._withheldLink(title.trim(), title);
  },

  /**
   * A title that resolves to no entry because its redirect is withheld under
   * a source-revision claim leads to that claim instead of standing as a
   * dead name.
   */
  _withheldLink(title, shown) {
    const claim = typeof Edit.sourceRevisionClaim === 'function'
      ? Edit.sourceRevisionClaim(null, title)
      : null;
    if (!claim) return esc(shown);
    const pid = String(claim.subject['@id']).split('/').pop();
    return `<a href="#entry=${esc(pid)}">${esc(shown)}</a> <span class="field-sub">redirect withheld,
      open claim</span>`;
  },

  // ---------------------------------------------------------------------------
  // Edit layout — the full adjudication table (localhost EIL mode).
  // ---------------------------------------------------------------------------

  // The patch contract addresses the source page, so an editable row carries
  // the page value even where the publications above hold one of their own.
  PAGE_SCOPE: 'This value belongs to the source page as a whole. An edit here applies to the '
    + 'page record, not to one of its publications.',

  /**
   * The scope line of the page record.
   *
   * A page with several publications shows their blocks above the table, and
   * the table holds one value per field for all of them, so the difference is
   * said where the editing happens rather than left to be inferred.
   */
  _pageRecordNote(entry, state) {
    const count = state.status === 'ready'
      ? state.publications.length
      : Number(entry.publicationCount);
    if (!(count > 1)) return '';
    return `<p class="review-flag" role="note"><span class="review-flag-label">Scope</span>
      The page record holds one value per field for a page with ${count} publications. An edit
      here applies to the page record, not to one publication.</p>`;
  },

  _buildEditContent(entry) {
    const state = this._publicationState(entry);
    if (state.status === 'idle') {
      this.loadPublications(entry).then(() => this._refresh(entry.sourcePageId));
    }
    let html = '';
    const rows = [];
    const contestedAuthority = this._contestedAuthorityCell(entry);
    const editRow = (label, fieldName) => {
      const has = entry[fieldName] != null && entry[fieldName] !== '';
      // The search snippet is an editing aid under the row, never the chain's
      // passage, so the producer button stays at the value.
      return this.row(label, this._editCell(fieldName, entry), fieldName, entry, null, this.PAGE_SCOPE,
        null, { text: has ? String(entry[fieldName]) : 'not recorded', empty: !has,
          noteHtml: this._fieldEvidence(fieldName, entry) });
    };

    rows.push(this.row('Title', `<span${titleAttrs(entry, entry.title)}>${esc(entry.title)}</span>`,
      'title', entry, null, null, null, { text: entry.title }));

    if (entry.originalTitle && entry.originalTitle !== entry.title) {
      rows.push(this.row('Original title',
        `<span${titleAttrs(entry, entry.originalTitle)}>${esc(entry.originalTitle)}</span>`,
        'originalTitle', entry, null, null, null, { text: entry.originalTitle }));
    }

    if (entry.year) {
      const period = entry.timePeriod ? ` — ${PERIOD_LABELS[entry.timePeriod] || entry.timePeriod}` : '';
      rows.push(this.row('Year', `${entry.year}${period}`, 'year', entry, null, null, null,
        { text: String(entry.year) }));
    }

    rows.push(editRow('Publisher', 'publisher'));
    if (entry.publisher) {
      rows.push(this.row('Authority candidates', this._authorityCell(entry, 'publisher')));
    }

    rows.push(editRow('Location', 'location'));
    if (entry.location) {
      rows.push(this.row('Authority candidates', this._authorityCell(entry, 'location')));
    }

    if (contestedAuthority) {
      rows.push(this.row('Authority status', contestedAuthority));
    }

    if (entry.language) {
      rows.push(this.row('Language', this._languageValue(entry), 'language', entry, null, null, null,
        { text: entry.language }));
    }

    rows.push(editRow('Pages', 'pageCount'));

    rows.push(editRow('Translator', 'translator'));
    if (entry.translator) {
      rows.push(this.row('Authority candidates', this._authorityCell(entry, 'person')));
    }

    if (entry.categories && entry.categories.length) {
      rows.push(this.row('Categories', entry.categories.map(c => ({
        html: `<a href="#category=${encodeURIComponent(c)}">${esc(c)}</a>`, text: c })),
      'categories', entry));
    }
    for (const r of this._pageRows(entry, entry, state.status === 'ready' ? state.publications : null)) {
      if (!r.includes('>Categories<')) rows.push(r);
    }

    html += this._triageBlock(entry);
    // The publications stay as the reading view shows them and stay read-only,
    // because the patch contract carries no target for a single one of them.
    html += state.status === 'ready'
      ? this._publicationBlocks(entry, state,
        this._pageFlagPlacement(entry, state.publications).byPublication)
      : this._publicationLoadNote(state);
    html += `<section class="detail-section page-record">
      <h3 class="detail-section-heading">Page record</h3>
      ${this._pageRecordNote(entry, state)}
      <div class="meta-table">${rows.join('')}</div>
    </section>`;
    html += this._claimsLoadNote();
    html += this._contestedClaimsBlock(entry, this._unplacedEditionClaims(entry, state));

    html += this._sourceRevisionNote(entry);
    // In edit mode the source is the adjudication reference: kept open.
    if (entry.fullBibliographicEntry) {
      html += `
        <div class="detail-section detail-evidence">
          <h3 class="detail-section-heading">Source — verify each field against this</h3>
          <div class="detail-bibentry">${this._sourceBody(entry.fullBibliographicEntry,
            state.status === 'ready' ? state.publications : null, entry)}</div>
          ${this._provenanceLine(entry)}
        </div>
      `;
    }

    if (entry.seeAlso && entry.seeAlso.length) {
      const refs = entry.seeAlso.map(ref => this.makeLink(ref));
      html += `
        <div class="detail-section">
          <h3 class="detail-section-heading">See Also</h3>
          <div>${refs.join(', ')}</div>
        </div>
      `;
    }

    html += this._actionBar(entry);
    return html;
  },

  // ---------------------------------------------------------------------------
  // Shared building blocks
  // ---------------------------------------------------------------------------

  _actionBar(entry) {
    const pid = entry.sourcePageId;
    const state = this._publicationState(entry);
    const all = state.status === 'ready' && state.publications.length > 1 ? ' all' : '';
    return `
      <div class="action-bar">
        <button class="action-btn" data-export="bibtex" data-pid="${pid}" title="Export BibTeX">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          Cite${all} (BibTeX)
        </button>
        <button class="action-btn" data-export="ris" data-pid="${pid}" title="Export RIS">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>
          Cite${all} (RIS)
        </button>
        <button class="action-btn" data-export="jsonld" data-pid="${pid}" title="Download JSON-LD">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>
          JSON-LD
        </button>
        <a class="action-btn" href="#docs/playground/${pid}" title="Open this entry in the JSON-LD playground">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
          Playground
        </a>
        <button class="action-btn" data-export="permalink" data-pid="${pid}" data-permalink="${pid}" title="Copy permalink">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>
          Permalink
        </button>
      </div>
    `;
  },

  _provenanceLine(entry) {
    return `<div class="detail-provenance" title="Identifiers of this source record">
      <span>Page ID: ${entry.sourcePageId}</span>
      ${entry.sourceTextId != null ? `<span>Text ID: ${entry.sourceTextId}</span>` : ''}
      ${entry.sourceBlobId != null ? `<span>Blob: ${entry.sourceBlobId}</span>` : ''}
      ${this._revisionLine(entry)}
    </div>`;
  },

  /** The first and last revision of the page the text was taken from. */
  _revisionLine(entry) {
    const rec = this._recordOf(entry, null, {});
    const rev = rec.revision;
    if (!rev) return '';
    const one = item => (item ? `${esc(item.id)}${item.date ? ` of ${esc(item.date)}` : ''}` : '');
    const words = rev.first && rev.last && String(rev.first.id) !== String(rev.last.id)
      ? `Revisions ${one(rev.first)} to ${one(rev.last)}`
      : `Revision ${one(rev.first || rev.last)}`;
    return `<span data-key="revisionDates">${words}</span>`;
  },

  /**
   * One value row, drawn by RecordCard.row.
   *
   * `value` is the markup of one value, or a list of {html, text, key?, ctx?}
   * for a row of several, so each value gets its own chain. A row without a
   * field (an authority candidate block, a decision control) carries no chain.
   * `opts` carries the chain context: the publication, a recorded passage, a
   * derivation, and the row layout.
   */
  row(label, value, fieldName, entry, provenance, helpExtra, dataKey, opts = {}) {
    const items = Array.isArray(value) ? value : [{ html: value, text: opts.text }];
    return RecordCard.row(this._rowModel(label, items, fieldName || null, entry,
      Object.assign({ helpExtra, dataKey }, opts)));
  },

  _rowModel(label, items, key, entry, opts = {}) {
    const pid = entry ? entry.sourcePageId : 'x';
    const scope = this._chainScope;
    const r = {
      key,
      dataKey: opts.dataKey || key || undefined,
      label,
      help: this.helpText(label, opts.helpExtra),
      labelExtra: key && entry ? this._fieldReview(key, entry) : '',
      layout: opts.layout,
      listClass: opts.listClass,
      separator: opts.separator,
      note: opts.note ? esc(opts.note) : (opts.noteHtml || ''),
      idBase: `${pid}-${opts.scope || 'page'}-${key || 'row'}`,
      values: [],
    };
    // Ids stay unique inside one card when two rows share a key.
    if (scope) {
      scope.bases = scope.bases || new Set();
      const base = r.idBase;
      for (let n = 2; scope.bases.has(r.idBase); n += 1) r.idBase = `${base}-${n}`;
      scope.bases.add(r.idBase);
    }
    const seen = new Map();
    r.values = items.map((item, i) => {
      const text = item.text != null && item.text !== '' ? String(item.text) : this._plain(item.html);
      const v = { html: item.html, text };
      if (item.label) {
        v.label = item.label;
        v.key = item.key;
      }
      if (!key || !entry || opts.chain === false) return v;
      const ordinal = seen.get(this._loose(text)) || 0;
      seen.set(this._loose(text), ordinal + 1);
      const ctx = Object.assign({ pub: opts.pub, passage: opts.passage, derivedFrom: opts.derivedFrom,
        empty: opts.empty, reason: opts.reason, statement: opts.statement,
        statementIndex: opts.statementIndex, text, index: i, count: items.length, ordinal }, item.ctx || {});
      return Object.assign(v, this._valueChain(item.key || key, entry, ctx));
    });
    const sourceText = scope ? scope.model.sourceText.text : '';
    r.values.forEach((v, i) => {
      if (!v.chain) return;
      const id = RecordCard.chainId(r, v, i);
      const p = v.chain.passage;
      // A located value passage is marked in the source text the card shows,
      // and the chain leads there; offsets outside that text mark nothing. A
      // publication's own passage is already marked as its block.
      if (scope && key !== 'sourceSlice' && p && Number.isInteger(p.textStart)
          && Number.isInteger(p.textEnd) && p.textStart >= 0 && p.textEnd > p.textStart
          && p.textEnd <= sourceText.length) {
        const sharedLanguageMark = v.key === 'languageCode' && scope.marks.find(mark =>
          mark.key === 'language' && mark.start === p.textStart && mark.end === p.textEnd);
        p.markId = sharedLanguageMark ? sharedLanguageMark.id : `mark-${id}`;
        if (!sharedLanguageMark) scope.marks.push({ start: p.textStart, end: p.textEnd,
          kind: 'value', key: v.key || r.key, id: p.markId });
      }
      if (scope) scope.chains.set(id, { r, i });
    });
    return r;
  },

  makeLink(title) {
    const pid = App.titleMap.get(title) || (App.data.redirects && App.data.redirects[title]);
    if (pid) return `<a href="#entry=${pid}">${esc(title)}</a>`;
    return this._withheldLink(title, title);
  },
};

// Event delegation for everything the detail card renders. The card HTML is
// rebuilt on every change, so handlers live on the document and read their
// arguments from data attributes instead of being interpolated into markup.
if (typeof document !== 'undefined' && document.addEventListener) {
  document.addEventListener('click', (ev) => {
    const target = ev.target.closest ? ev.target : null;
    if (!target) return;

    // A producer button opens and closes the chain of its value; Enter and
    // Space reach it as a click, because it is a button.
    const producer = target.closest('button.rc-producer-btn[aria-controls]');
    if (producer) {
      Detail.toggleChain(producer);
      return;
    }
    const show = target.closest('button[data-rc-show]');
    if (show) {
      Detail.showMark(show.dataset.rcShow);
      return;
    }

    // The mark at a contested value points into its own card. The jump is made
    // here rather than by the browser, because the router reads a fragment as
    // a route and would leave the entry.
    const claimLink = target.closest('.contested-mark');
    if (claimLink) {
      ev.preventDefault();
      const block = document.getElementById(claimLink.getAttribute('href').slice(1));
      if (block) {
        block.scrollIntoView({ block: 'nearest' });
        block.focus();
      }
      return;
    }

    // Every export control of a card carries data-export, in the bar at its
    // foot as well as in a publication heading, and nothing else does.
    const exportBtn = target.closest('[data-export]');
    if (exportBtn) {
      const pid = Number(exportBtn.dataset.pid);
      const index = exportBtn.dataset.index;
      const fn = Export[exportBtn.dataset.export];
      if (typeof fn === 'function') {
        fn.call(Export, pid, index === undefined ? undefined : Number(index));
      }
      return;
    }

    const fieldBtn = target.closest('.meta-value .field-btn[data-act]');
    if (fieldBtn) {
      const pid = Number(fieldBtn.dataset.pid);
      const field = fieldBtn.dataset.field;
      if (fieldBtn.dataset.act === 'accept') Edit.accept(pid, field);
      else if (fieldBtn.dataset.act === 'revert') Edit.revert(pid, field);
      else if (fieldBtn.dataset.act === 'add-focus') {
        const cell = fieldBtn.parentElement.querySelector(
          `.editable-field[data-field="${field}"]`
        );
        if (cell) cell.focus();
      }
      return;
    }

    const authBtn = target.closest('.reconciliation-block .reconciliation-btn[data-act]');
    if (authBtn) {
      const pid = Number(authBtn.dataset.pid);
      const kind = authBtn.dataset.kind;
      const act = authBtn.dataset.act;
      if (kind === 'location') {
        if (act === 'undo') Edit.revertLocationDecision(pid);
        else Edit.decideLocation(pid, act, authBtn.dataset.qid || null);
      } else if (act === 'undo') {
        Edit.revertAgentDecision(pid, kind);
      } else {
        Edit.decideAgent(pid, kind, act, authBtn.dataset.qid || null);
      }
    }
  });

  // Escape closes the chain the focus is in or on, before any other Escape of
  // the view acts, and the focus returns to the value's button. The capture
  // phase runs this ahead of the result list's own Escape.
  document.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Escape' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    const t = ev.target;
    if (!t || !t.closest) return;
    const panel = t.closest('.rc-chain:not([hidden])');
    const btn = panel
      ? document.querySelector(`button.rc-producer-btn[aria-controls="${panel.id}"]`)
      : t.closest('button.rc-producer-btn[aria-expanded="true"]');
    if (!btn) return;
    ev.preventDefault();
    ev.stopPropagation();
    Detail.closeChain(panel || document.getElementById(btn.getAttribute('aria-controls')), btn);
    btn.focus();
  }, true);

  // contenteditable keys: Enter commits (a line break in a single-value field
  // is never wanted), Escape restores the rendered value and leaves the field.
  document.addEventListener('keydown', (ev) => {
    const cell = ev.target.closest ? ev.target.closest('.editable-field') : null;
    if (!cell) return;
    if (ev.key === 'Enter') {
      ev.preventDefault();
      cell.blur();
    } else if (ev.key === 'Escape') {
      ev.preventDefault();
      cell.textContent = cell.dataset.rendered || '';
      cell.blur();
    }
  });

  // blur does not bubble; focusout is the delegated equivalent.
  document.addEventListener('focusout', (ev) => {
    const cell = ev.target.closest ? ev.target.closest('.editable-field') : null;
    if (cell) Edit.trackChange(cell);
  });
}
