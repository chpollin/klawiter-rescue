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
  edit: 'M4 16L17 3l4 4L8 20l-5 1zM14 6l4 4',
  previous: 'M15 5l-7 7 7 7',
  next: 'M9 5l7 7-7 7',
  confirm: 'M4 13l5 5L20 6',
  defer: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M12 7v5l4 2',
  reset: 'M4 5v6h6M4 11a8 8 0 1 1 2 7',
  download: 'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',
  info: 'M12 3a9 9 0 1 1 0 18 9 9 0 0 1 0-18M12 11v5m0-9v.5',
  title: 'M4 7V4h16v3M12 4v16m-4 0h8',
  inspect: 'M10 3a7 7 0 1 1 0 14 7 7 0 0 1 0-14M15 15l6 6',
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
    body.innerHTML = 'This local export contains no missing titles or other findings. <a href="#data/quality">Return to Data Quality</a>';
    return;
  }
  body.removeAttribute('role');
  body.innerHTML = `
    <div class="title-row title-tools">
      <div id="title-queues" class="title-row" role="group" aria-label="Review queue">
        <button id="title-titles">${icon('title')}Missing titles <span></span></button>
        <button id="title-other">${icon('inspect')}Other findings <span></span></button>
      </div>
      <div id="title-filters" role="group" aria-label="Filter by status"></div>
      <span class="visually-hidden" role="status" id="title-progress"></span>
      <button id="title-export" hidden>${icon('download')}Download titles (JSON)</button>
      <a href="#data/quality">Data Quality</a>
    </div>
    <p id="title-warning" role="alert"></p>
    <p id="title-complete" role="status"></p>
    <div class="title-desk">
      <div id="title-list" role="group" aria-label="Publications"></div>
      <div id="title-pager" class="title-row">
        <button id="title-previous" aria-label="Previous item">${icon('previous')}</button>
        <span id="title-position" role="status"></span>
        <button id="title-next" aria-label="Next item">${icon('next')}</button>
      </div>
      <article id="title-record">
        <div class="title-row title-heading">
          <h2 tabindex="-1" id="title-imprint"></h2>
          ${help('source', 'Source and review history', '')}
        </div>
        <p id="title-issue"></p>
        <p id="title-reason"></p>
        <p id="title-note"></p>
        <div class="title-passage">
          <div id="title-marks" aria-hidden="true"></div>
          <textarea readonly spellcheck="false" id="title-source" aria-label="Source passage" aria-describedby="tip-source"></textarea>
        </div>
        <p id="title-readonly"></p>
        <div id="title-edit">
          <textarea id="title-value" aria-label="Publication title" rows="2" spellcheck="false" placeholder="Type the exact title from the passage" aria-describedby="title-error"></textarea>
          <p id="title-error" role="status"></p>
          <button id="title-restore">${icon('reset')}Restore AI suggestion</button>
        </div>
        <div class="title-row title-actions">
          <button id="title-confirm">${icon('confirm')}Confirm title</button>
          <button id="title-pencil" aria-label="Edit title" title="Edit title" aria-expanded="false" aria-controls="title-edit">${icon('edit')}</button>
          <button id="title-reviewed">${icon('confirm')}No correction needed</button>
          <button id="title-defer">${icon('defer')}Defer</button>
          <button id="title-reset">${icon('reset')}Reset decision</button>
          <button id="title-more" aria-label="Wider Wiki context" title="Wider Wiki context" aria-controls="title-context" aria-expanded="false">${icon('source')}</button>
          <button id="title-code" aria-label="TEI preview" title="TEI preview" aria-controls="title-preview" aria-expanded="false">${icon('code')}</button>
        </div>
        <p id="title-storage" role="status"></p>
        <dl id="title-evidence"></dl>
        <div id="title-context" hidden><p></p></div>
        <div id="title-preview" hidden>
          <code></code>
          <p>Level m marks a standalone title. Level a marks a contribution. Only confirmed titles enter the download.</p>
        </div>
      </article>
    </div>`;
  body.querySelectorAll('.title-help').forEach(bindHelp);
  const field = name => body.querySelector('#title-' + name);
  const list = field('list');
  const source = field('source');
  const value = field('value');
  const decisions = new Map();
  function expand(name, open) {
    const button = field(name);
    button.setAttribute('aria-expanded', String(open));
    body.querySelector('#' + button.getAttribute('aria-controls')).hidden = !open;
  }
  for (const name of ['pencil', 'more', 'code']) {
    const button = field(name);
    button.onclick = () => {
      const open = button.getAttribute('aria-expanded') !== 'true';
      if (!open && name === 'pencil' && value.value && problem(current.passage, value.value)) {
        value.focus();
        return;
      }
      expand(name, open);
      if (open && name === 'pencil') value.focus();
    };
  }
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
    if (saved?.state === 'reviewed' && !isTitle(item)) continue;
    if (saved?.state !== 'deferred' && !patches([item], decisions).patches.length) decisions.delete(id);
  }

  const states = { all: 'All', open: 'Open', confirmed: 'Confirmed', reviewed: 'Reviewed', deferred: 'Deferred' };
  const status = item => decisions.get(key(item))?.state || 'open';
  const drafts = new Map();
  const titles = items.filter(isTitle);
  const others = items.filter(item => !isTitle(item));
  let queue = titles.length ? titles : others;
  const first = () => queue.find(item => status(item) === 'open') || queue[0];
  let current = first();
  let filter = 'all';
  const visible = item => isTitle(item) === (queue === titles) && (filter === 'all' || status(item) === filter);
  const marks = field('marks');
  for (const [name, group] of [['titles', titles], ['other', others]]) {
    const button = field(name);
    button.querySelector('span').textContent = group.length;
    button.disabled = !group.length;
    button.onclick = () => {
      if (queue === group) return;
      queue = group;
      filter = 'all';
      show(first());
    };
  }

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
    const group = isTitle(item) ? titles : others;
    const matching = group.filter(row => row.pageTitle === item.pageTitle);
    const suffix = matching.length > 1 ? item.year || item.teiId : '';
    button.firstChild.textContent = item.pageTitle + (suffix ? ' (' + suffix + ')' : '');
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
    const counts = { all: queue.length, open: 0, confirmed: 0, reviewed: 0, deferred: 0 };
    const shown = queue.filter(visible);
    const index = shown.indexOf(current);
    field('position').textContent = (index + 1) + ' of ' + shown.length;
    for (const [name, step] of [['previous', -1], ['next', 1]]) {
      const target = shown[index + step];
      field(name).disabled = !target;
      field(name).onclick = target ? () => show(target) : null;
    }
    field('titles').setAttribute('aria-pressed', String(queue === titles));
    field('other').setAttribute('aria-pressed', String(queue === others));
    rows.forEach((button, i) => {
      const row = items[i];
      const state = status(row);
      if (isTitle(row) === (queue === titles)) counts[state]++;
      button.hidden = !visible(row);
      button.tabIndex = row === current ? 0 : -1;
      button.setAttribute('aria-current', String(row === current));
      const info = [isTitle(row) ? '' : row.issue || row.field,
        state === 'open' ? '' : states[state]].filter(Boolean);
      button.lastChild.innerHTML = state === 'open' ? '' : icon(state === 'deferred' ? 'defer' : 'confirm');
      button.lastChild.append(info.join(' / '));
    });
    Object.entries(states).forEach(([name, label], i) => {
      const btn = filters[i];
      btn.textContent = name === 'all' ? label : label + ' ' + counts[name];
      btn.setAttribute('aria-pressed', String(filter === name));
      btn.disabled = !counts[name];
      btn.hidden = !counts[name] || counts.open === counts.all;
    });
    field('progress').textContent = counts.open + ' open, ' +
      (queue === titles ? counts.confirmed + ' confirmed' : counts.reviewed + ' reviewed') + ', ' + counts.deferred + ' deferred';
    field('export').hidden = !titles.some(item => status(item) === 'confirmed');
    field('complete').textContent = counts.open ? '' : counts.confirmed
      ? 'No open titles remain. Review your decisions or download confirmed titles.'
      : 'No open items remain. Reset a decision to reopen it.';
    const active = rows[items.indexOf(current)];
    if (active.offsetTop < list.scrollTop || active.offsetTop + active.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = active.offsetTop;
    }
  }

  function paint() {
    const parts = ranges(current.passage, value.value, !value.readOnly && value.value === current.suggestion ? current.suggestion : '');
    const nodes = parts.map(part => {
      const span = document.createElement('span');
      span.textContent = part.text;
      span.classList.toggle('title-hit', part.title);
      span.classList.toggle('title-ai', part.proposed);
      return span;
    });
    marks.replaceChildren(...nodes);
    marks.scrollTop = source.scrollTop;
  }

  function validate() {
    const error = problem(current.passage, value.value);
    field('error').textContent = value.value ? error : '';
    field('confirm').disabled = !!error || !isTitle(current);
    field('confirm').innerHTML = value.value ? icon('confirm') + 'Confirm title' : 'Select a title in the text';
    field('restore').hidden = value.readOnly || !current.suggestion || value.value === current.suggestion;
    field('confirm').setAttribute('aria-label', value.value && !error ? 'Confirm title ' + value.value : 'Confirm title');
    const xml = preview(current, value.value);
    field('code').hidden = !xml;
    if (!xml) expand('code', false);
    field('preview').querySelector('code').textContent = xml;
    paint();
  }

  function show(item) {
    current = item;
    const saved = decisions.get(key(item));
    updateList();
    field('imprint').textContent = item.pageTitle;
    field('issue').textContent = saved?.state === 'confirmed' ? 'Title confirmed locally'
      : isTitle(item) ? '' : item.issue || item.field;
    field('reason').textContent = isTitle(item) && item.suggestion ? '' : item.reason || '';
    field('note').textContent = item.note || '';
    body.querySelector('#tip-source').textContent = [
      'Wiki page ' + item.pageId + ', ' + item.teiId + '.',
      item.suggestion ? 'The pale highlight marks a proposal by AI.' : '',
      item.agentReview, item.suggestion ? item.reason : '',
    ].filter(Boolean).join(' ');
    field('readonly').textContent = saved?.state === 'reviewed' ? 'Reviewed locally. No correction needed.' : '';
    field('more').hidden = !item.context || item.context === item.passage;
    expand('more', false);
    expand('code', false);
    field('context').querySelector('p').textContent = item.context || '';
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
    expand('pencil', !value.readOnly && drafts.has(key(item)));
    field('pencil').hidden = value.readOnly;
    field('confirm').hidden = value.readOnly;
    field('reviewed').hidden = isTitle(item) || !!saved;
    field('storage').textContent = '';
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
    if (!memory.has(id)) field('storage').textContent = saved ? 'Decision saved in this browser.' : 'Local decision removed.';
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
    expand('pencil', true);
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
  field('reviewed').onclick = () => {
    if (!isTitle(current)) decide({ state: 'reviewed' });
  };
  field('reset').onclick = () => decide(null);
  field('export').onclick = () => downloadBlob(JSON.stringify(patches(items, decisions), null, 2),
    'klawiter-title-patches.json', 'application/json');
  show(current);
}
