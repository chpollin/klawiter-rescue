// A decision belongs to one source revision, never to the page as a whole.
const prefix = 'klawiter.title-review.v1.';
const memory = new Map();

export function problem(passage, title) {
  if (typeof title !== 'string' || !title.trim()) return 'Select or type the title exactly as it appears in the passage.';
  if (title !== title.trim() || !passage.includes(title)) return 'Use the exact wording without spaces at either end.';
  if (passage.indexOf(title) !== passage.lastIndexOf(title)) return 'This wording occurs more than once. Select a unique title or defer.';
  return '';
}

export function key({ pageId, publicationId, teiId, sourceSha256 }) {
  return prefix + [pageId, publicationId, teiId, sourceSha256].join('|');
}

/** @param {Map<string, {state:string, title?:string, date?:string}>} decisions */
export function patches(items, decisions) {
  const patches = [];
  for (const item of items) {
    const saved = decisions.get(key(item));
    if (saved?.state !== 'confirmed' || problem(item.passage, saved.title)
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
  const response = await fetch('local/title-review.json', { cache: 'no-store' });
  if (!response.ok) throw Error('Title list unavailable');
  const { version, items } = await response.json();
  if (!panel.isConnected || location.hash !== '#titles') return;
  if (version !== 1 || !Array.isArray(items) || items.some(item =>
    !Number.isInteger(item.pageId) || !item.publicationId || !item.teiId
    || !/^[a-f0-9]{64}$/.test(item.sourceSha256) || typeof item.passage !== 'string')
    || new Set(items.map(item => item.publicationId)).size !== items.length) throw Error('Invalid title list');

  const body = panel.lastElementChild;
  if (!items.length) {
    body.innerHTML = 'No publication titles need review. <a href="#data/quality">Return to Data Quality</a>';
    return;
  }
  body.removeAttribute('role');
  body.innerHTML = `
    <div class="title-row">
      <span role="status" id="title-progress"></span>
      <a href="#data/quality">Data Quality</a>
    </div>
    <p id="title-warning" role="alert"></p>
    <select aria-label="Publication" id="title-list"></select>
    <h2 id="title-imprint"></h2>
    <label for="title-source" id="title-instruction"></label>
    <textarea readonly rows="4" id="title-source"></textarea>
    <p id="title-note"></p>
    <label for="title-value" id="title-label"></label>
    <textarea id="title-value" rows="2" spellcheck="false" aria-describedby="title-error"></textarea>
    <p id="title-error" role="status"></p>
    <div class="title-row">
      <button id="title-confirm">Confirm title</button>
      <button id="title-defer">Defer</button>
      <button id="title-reset">Reset decision</button>
    </div>
    <div class="title-row">
      <span id="title-storage">Decisions stay in this browser.</span>
      <button id="title-export">Download confirmed titles (JSON)</button>
    </div>`;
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

  let current = items.find(item => !decisions.has(key(item))) || items[0];
  function validate() {
    const error = problem(current.passage, value.value);
    field('error').textContent = value.value ? error : '';
    field('confirm').disabled = !!error;
    field('label').textContent = value.readOnly ? 'Confirmed title'
      : current.suggestion && value.value === current.suggestion ? 'Title suggested by an AI agent' : 'Publication title';
  }

  function show(item) {
    current = item;
    const saved = decisions.get(key(item));
    const count = patches(items, decisions).patches.length;
    const deferred = items.filter(row => decisions.get(key(row))?.state === 'deferred').length;
    const open = items.length - count - deferred;
    field('progress').textContent = open + ' open, ' + count + ' confirmed, ' + deferred + ' deferred';
    list.replaceChildren(...items.map((row, i) => new Option(
      [i + 1, decisions.get(key(row))?.state || 'open', row.year, row.pageTitle].filter(Boolean).join(' / '),
      i, false, row === item)));
    field('imprint').textContent = [item.publisher, item.place].filter(Boolean).join(', ') || item.pageTitle;
    source.value = item.passage;
    source.scrollTop = 0;
    field('note').textContent = item.note || '';
    value.value = saved?.title || item.suggestion || '';
    value.readOnly = saved?.state === 'confirmed';
    field('instruction').textContent = value.readOnly ? 'Wiki passage'
      : 'Select the title in the Wiki passage or type it below.';
    field('confirm').hidden = field('defer').hidden = value.readOnly;
    field('defer').disabled = saved?.state === 'deferred';
    field('reset').hidden = !saved;
    field('export').hidden = !count;
    validate();
  }

  function decide(saved) {
    const id = key(current);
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
    const start = list.selectedIndex + 1;
    const next = saved && items.slice(start).concat(items.slice(0, start)).find(item => !decisions.has(key(item)));
    show(next || current);
    list.focus();
  }

  source.onselect = () => {
    if (value.readOnly || source.selectionStart === source.selectionEnd) return;
    value.value = source.value.slice(source.selectionStart, source.selectionEnd).trim();
    validate();
  };
  value.oninput = validate;
  list.onchange = () => show(items[list.selectedIndex]);
  field('confirm').onclick = () => {
    if (!problem(current.passage, value.value)) {
      decide({ state: 'confirmed', title: value.value, date: new Date().toISOString() });
    }
  };
  field('defer').onclick = () => decide({ state: 'deferred' });
  field('reset').onclick = () => decide(null);
  field('export').onclick = () => downloadBlob(JSON.stringify(patches(items, decisions), null, 2),
    'klawiter-title-patches.json', 'application/json');
  show(current);
}
