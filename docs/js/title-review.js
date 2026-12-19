// A decision belongs to one source revision, never to the page as a whole.
const prefix = 'klawiter.title-review.v1.';
const memory = new Map();

export function problem(passage, title) {
  if (typeof title !== 'string' || !title.trim()) return 'Select or type the title exactly as it appears in the passage.';
  if (title !== title.trim() || !passage.includes(title)) return 'Use the exact wording without spaces at either end.';
  if (passage.indexOf(title) !== passage.lastIndexOf(title)) return 'This wording occurs more than once. Select a unique title or defer.';
  return '';
}

function isTitle(item) {
  return !item.field || item.field === 'title';
}

export function key(item) {
  const { pageId, publicationId, teiId, sourceSha256 } = item;
  const parts = [pageId, publicationId, teiId, sourceSha256];
  if (!isTitle(item)) parts.push(item.field, item.issue || '');
  return prefix + parts.join('|');
}

export function preview(item, title) {
  if (!isTitle(item) || problem(item.passage, title)) return '';
  const level = ['a', 'm'].includes(item.teiLevel) ? ` level="${item.teiLevel}"` : '';
  return `<title${level}>${title.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')}</title>`;
}

// Split at both sets of boundaries so overlapping readings remain distinguishable.
export function ranges(passage, draft, suggestion) {
  const locate = text => {
    if (problem(passage, text)) return null;
    const start = passage.indexOf(text);
    return [start, start + text.length];
  };
  const title = draft === suggestion ? null : locate(draft);
  const proposed = locate(suggestion);
  const edges = [...new Set([0, passage.length, ...title || [], ...proposed || []])].sort((a, b) => a - b);
  const covers = (span, i) => !!span && span[0] <= i && i < span[1];
  return edges.slice(1).map((end, i) => ({
    text: passage.slice(edges[i], end), title: covers(title, edges[i]), proposed: covers(proposed, edges[i]),
  }));
}

const paths = {
  confirm: 'M4 13l5 5L20 6',
  defer: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M12 7v5l4 2',
  reset: 'M4 5v6h6M4 11a8 8 0 1 1 2 7',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  info: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M12 11v5m0-9v.5',
  open: 'M12 4a8 8 0 1 1 0 16 8 8 0 0 1 0-16',
  source: 'M4 3h16v18H4zM8 8h8M8 12h8M8 16h4',
  code: 'M7 6l-6 6 6 6M17 6l6 6-6 6M14 4l-4 16',
};

function icon(name) {
  return `<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}

function help(id, label, tip) {
  return `<span class="title-help"><button type="button" aria-label="${label}" aria-describedby="tip-${id}">
    ${icon('info')}</button><span role="tooltip" id="tip-${id}" hidden>${tip}</span></span>`;
}

function bindHelp(wrapper) {
  const button = wrapper.querySelector('button');
  const tip = wrapper.lastElementChild;
  const close = () => { tip.hidden = true; };
  wrapper.onpointerenter = e => { if (e.pointerType === 'mouse') tip.hidden = false; };
  wrapper.onpointerleave = () => { if (!button.matches(':focus')) close(); };
  button.onfocus = () => { if (button.matches(':focus-visible')) tip.hidden = false; };
  button.onblur = close;
  button.onclick = e => {
    if (e.pointerType !== 'mouse' && e.detail) tip.hidden = !tip.hidden;
    else tip.hidden = false;
    button.focus({ preventScroll: true });
  };
  button.onkeydown = e => { if (e.key === 'Escape') close(); };
}

/** @param {Map<string, {state:string, title?:string, date?:string}>} decisions */
export function patches(items, decisions) {
  const patches = [];
  for (const item of items) {
    const saved = decisions.get(key(item));
    if (!isTitle(item) || saved?.state !== 'confirmed' || problem(item.passage, saved.title)
      || typeof saved.date !== 'string' || !Number.isFinite(Date.parse(saved.date))
      || new Date(saved.date).toISOString() !== saved.date) continue;
    const { pageId, publicationId, teiId, sourceSha256 } = item;
    patches.push({ pageId, publicationId, teiId, field: 'title', action: 'add',
      oldValue: null, newValue: saved.title, sourceSha256, source: 'human',
      edited_by: 'Editor (SZD)', edited_at: saved.date });
  }
  return { titlePatchVersion: 1, patches };
}

export async function review(panel) {
  panel.querySelector('h1').textContent = 'Publication review';
  const response = await fetch('local/title-review.json', { cache: 'no-store' });
  if (!response.ok) throw Error('Title list unavailable');
  const { version, items } = await response.json();
  if (!panel.isConnected || location.hash !== '#titles') return;
  if (version !== 1 || !Array.isArray(items) || items.some(item =>
    !Number.isInteger(item.pageId) || !item.publicationId || !item.teiId
    || !/^[a-f0-9]{64}$/.test(item.sourceSha256) || typeof item.passage !== 'string')
    || new Set(items.map(item => [item.publicationId, item.field || 'title', isTitle(item) ? '' : item.issue].join('|'))).size !== items.length) throw Error('Invalid review list');

  const body = panel.lastElementChild;
  if (!items.length) {
    body.innerHTML = 'No publications need review. <a href="#data/quality">Return to Data Quality</a>';
    return;
  }
  body.removeAttribute('role');
  body.innerHTML = `
    <div class="title-row title-tools">
      <div id="title-filters" role="group" aria-label="Filter by status"></div>
      <span class="visually-hidden" role="status" id="title-progress"></span>
      <button id="title-export" hidden>${icon('download')}Download titles (JSON)</button>
      <a href="#data/quality">Data Quality</a>
    </div>
    <p id="title-warning" role="alert"></p>
    <div class="title-desk">
      <div id="title-list" role="group" aria-label="Publications"></div>
      <article id="title-record">
        <h2 tabindex="-1" id="title-imprint"></h2>
        <p id="title-meta"></p>
        <div class="title-row">
          <label for="title-source">${icon('source')}Wiki passage</label>
          ${help('source', 'About the passage', 'Only text inside this passage can supply a title. The page heading and wider context help identify the publication.')}
        </div>
        <div class="title-passage">
          <div id="title-marks" aria-hidden="true"></div>
          <textarea readonly spellcheck="false" id="title-source"></textarea>
        </div>
        <div id="title-legend" class="title-row"></div>
        <details id="title-context"><summary>Wider Wiki context</summary><p></p></details>
        <dl id="title-evidence"></dl>
      </article>
      <section id="title-editor">
        <h2 id="title-issue"></h2>
        <p id="title-reason"></p>
        <p id="title-note"></p>
        <p id="title-agent"></p>
        <div id="title-edit">
          <label id="title-label" for="title-value"></label>
          <textarea id="title-value" rows="3" spellcheck="false" aria-describedby="title-error title-instruction"></textarea>
          <p id="title-error" role="status"></p>
          <p id="title-instruction">Select the title in the passage or type it exactly.</p>
          <button id="title-restore">${icon('reset')}Use AI suggestion</button>
        </div>
        <div class="title-row title-actions">
          <button id="title-confirm">${icon('confirm')}Confirm title</button>
          <button id="title-defer">${icon('defer')}Defer</button>
          <button id="title-reset">${icon('reset')}Reset decision</button>
        </div>
        <p id="title-storage">Decisions stay in this browser.</p>
        <div id="title-preview">
          <div class="title-row">
            <span>${icon('code')}TEI preview</span>
            ${help('tei', 'About the preview', 'The SZDKLA identifier selects the publication. Level m marks a standalone title. Level a marks a contribution. Download confirmed titles for review before release.')}
          </div>
          <code></code>
        </div>
      </section>
    </div>`;
  body.querySelectorAll('.title-help').forEach(bindHelp);
  const field = name => body.querySelector('#title-' + name);
  const list = field('list');
  const source = field('source');
  const value = field('value');
  const decisions = new Map();
  function warn() {
    field('storage').textContent = 'Download before leaving this tab.';
    field('warning').textContent = 'Browser storage unavailable. Changes may be lost on reload.';
  }
  for (const item of items) {
    const id = key(item);
    let saved;
    if (memory.has(id)) {
      saved = memory.get(id);
      warn();
    } else {
      try { saved = JSON.parse(localStorage.getItem(id)); }
      catch { warn(); }
    }
    decisions.set(id, saved);
    if (saved?.state !== 'deferred' && !patches([item], decisions).patches.length) decisions.delete(id);
  }

  const states = { all: 'All', open: 'Open', confirmed: 'Confirmed', deferred: 'Deferred' };
  const status = item => decisions.get(key(item))?.state || 'open';
  const drafts = new Map();
  let current = items.find(item => status(item) === 'open') || items[0];
  let filter = 'all';
  const visible = item => filter === 'all' || status(item) === filter;
  const marks = field('marks');

  const filters = Object.keys(states).map(name => {
    const button = document.createElement('button');
    field('filters').append(button);
    button.onclick = () => {
      filter = name;
      show(visible(current) ? current : items.find(visible));
    };
    return button;
  });

  function select(item) {
    show(item);
    const heading = field('imprint');
    heading.focus({ preventScroll: true });
    if (heading.getBoundingClientRect().top < 0 || heading.getBoundingClientRect().top > innerHeight / 2) {
      heading.scrollIntoView({ block: 'start' });
    }
  }

  const rows = items.map((item, index) => {
    const button = document.createElement('button');
    button.innerHTML = '<span></span><span></span>';
    button.firstChild.textContent = item.pageTitle;
    button.onclick = () => select(item);
    button.onkeydown = event => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      const dir = { ArrowUp: -1, ArrowDown: 1 }[event.key];
      if (!dir) return;
      event.preventDefault();
      let i = index + dir;
      while (rows[i]?.hidden) i += dir;
      if (rows[i]) {
        show(items[i]);
        rows[i].focus({ preventScroll: true });
      }
    };
    list.append(button);
    return button;
  });

  function updateList() {
    const counts = { all: items.length, open: 0, confirmed: 0, deferred: 0 };
    rows.forEach((button, i) => {
      const row = items[i];
      const state = status(row);
      counts[state]++;
      button.hidden = !visible(row);
      button.tabIndex = row === current ? 0 : -1;
      button.setAttribute('aria-current', String(row === current));
      const info = [row.year, isTitle(row) ? '' : row.issue || row.field,
        row.suggestion && state === 'open' ? 'AI suggestion' : '', states[state]].filter(Boolean);
      button.lastChild.innerHTML = icon({ confirmed: 'confirm', deferred: 'defer', open: 'open' }[state]);
      button.lastChild.append(info.join(' / '));
    });
    Object.entries(states).forEach(([name, label], i) => {
      const btn = filters[i];
      btn.textContent = label + ' ' + counts[name];
      btn.setAttribute('aria-pressed', String(filter === name));
      btn.disabled = !counts[name];
    });
    field('progress').textContent = counts.open + ' open, ' + counts.confirmed + ' confirmed, ' + counts.deferred + ' deferred';
    field('export').hidden = !counts.confirmed;
    const active = rows[items.indexOf(current)];
    if (active.offsetTop < list.scrollTop || active.offsetTop + active.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = active.offsetTop;
    }
  }

  function paint() {
    const parts = ranges(current.passage, value.value, value.readOnly ? '' : current.suggestion);
    const nodes = parts.map(part => {
      const span = document.createElement('span');
      span.textContent = part.text;
      span.classList.toggle('title-hit', part.title);
      span.classList.toggle('title-ai', part.proposed);
      return span;
    });
    marks.replaceChildren(...nodes);
    const legend = field('legend');
    legend.replaceChildren();
    if (parts.some(part => part.title)) {
      const hit = document.createElement('span');
      hit.className = 'title-hit';
      hit.textContent = value.readOnly ? 'Confirmed title' : 'Selected text';
      legend.append(hit);
    }
    if (parts.some(part => part.proposed)) {
      const ai = document.createElement('span');
      ai.className = 'title-ai';
      ai.textContent = 'AI suggestion';
      legend.append(ai);
    }
    marks.scrollTop = source.scrollTop;
  }

  function validate() {
    const error = problem(current.passage, value.value);
    field('error').textContent = value.value ? error : '';
    field('confirm').disabled = !!error || !isTitle(current);
    field('restore').hidden = value.readOnly || !current.suggestion || value.value === current.suggestion;
    field('label').textContent = value.readOnly ? 'Confirmed title'
      : current.suggestion && value.value === current.suggestion ? 'AI suggestion' : 'Publication title';
    const xml = preview(current, value.value);
    field('preview').hidden = !xml;
    field('preview').querySelector('code').textContent = xml;
    paint();
  }

  function show(item) {
    current = item;
    const saved = decisions.get(key(item));
    updateList();
    field('imprint').textContent = item.pageTitle;
    field('meta').textContent = [item.year, item.publisher, item.place, item.teiId].filter(Boolean).join(', ');
    field('issue').textContent = saved?.state === 'confirmed' ? 'Title confirmed locally'
      : item.issue || (isTitle(item) ? 'Missing title' : item.field);
    field('reason').textContent = item.reason || '';
    field('note').textContent = item.note || '';
    field('agent').textContent = item.agentReview || '';
    const context = field('context');
    context.hidden = !item.context || item.context === item.passage;
    context.open = false;
    context.querySelector('p').textContent = item.context || '';
    const evidence = field('evidence');
    evidence.replaceChildren();
    for (const { label, value } of item.evidence || []) {
      const dt = document.createElement('dt');
      dt.textContent = label;
      const dd = document.createElement('dd');
      dd.textContent = value;
      evidence.append(dt, dd);
    }
    source.value = item.passage;
    source.scrollTop = 0;
    value.value = isTitle(item) ? saved?.title ?? drafts.get(key(item)) ?? item.suggestion ?? '' : '';
    value.readOnly = !isTitle(item) || saved?.state === 'confirmed';
    field('edit').hidden = !isTitle(item);
    field('instruction').hidden = value.readOnly;
    field('confirm').hidden = value.readOnly;
    field('defer').hidden = !!saved;
    field('reset').hidden = !saved;
    validate();
  }

  function decide(saved) {
    const id = key(current);
    drafts.delete(id);
    if (saved) decisions.set(id, saved);
    else decisions.delete(id);
    try {
      if (saved) localStorage.setItem(id, JSON.stringify(saved));
      else localStorage.removeItem(id);
      memory.delete(id);
    } catch {
      memory.set(id, saved);
      warn();
    }
    const start = items.indexOf(current) + 1;
    const sequence = items.slice(start).concat(items.slice(0, start));
    const next = sequence.find(row => visible(row) && (filter === 'all' ? status(row) === 'open' : true));
    if (!next && !visible(current)) filter = 'all';
    select((saved || !visible(current)) && next || current);
  }

  source.onscroll = () => { marks.scrollTop = source.scrollTop; };
  value.oninput = () => {
    drafts.set(key(current), value.value);
    validate();
    const hit = marks.querySelector('.title-hit') || marks.querySelector('.title-ai');
    if (hit && (hit.offsetTop < source.scrollTop || hit.offsetTop + hit.offsetHeight > source.scrollTop + source.clientHeight)) {
      source.scrollTop = Math.max(0, hit.offsetTop - source.clientHeight / 3);
    }
  };
  source.onselect = () => {
    if (value.readOnly || source.selectionStart === source.selectionEnd) return;
    value.value = source.value.slice(source.selectionStart, source.selectionEnd).trim();
    drafts.set(key(current), value.value);
    validate();
  };
  field('restore').onclick = () => {
    value.value = current.suggestion;
    value.oninput();
    value.focus();
  };
  field('confirm').onclick = () => {
    if (isTitle(current) && !problem(current.passage, value.value)) {
      decide({ state: 'confirmed', title: value.value, date: new Date().toISOString() });
    }
  };
  field('defer').onclick = () => decide({ state: 'deferred' });
  field('reset').onclick = () => decide(null);
  field('export').onclick = () => downloadBlob(JSON.stringify(patches(items, decisions), null, 2),
    'klawiter-title-patches.json', 'application/json');
  show(current);
}
