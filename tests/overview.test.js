const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const docs = path.join(__dirname, '../docs');
const source = fs.readFileSync(path.join(docs, 'js/app.js'), 'utf8');
const overview = JSON.parse(fs.readFileSync(path.join(docs, 'data/overview.json'), 'utf8'));

test('public home defers records and retries the latest query after a failed download', async () => {
  const location = { hostname: 'public.test', hash: '' };
  const requests = [];
  let retry;
  const element = {
    classList: { add() {}, remove() {} },
    querySelector() { return element; },
    addEventListener(event, callback) { if (event === 'click') retry = callback; },
    value: 'schack',
  };
  const ctx = {
    location, window: { location }, URLSearchParams, clearTimeout,
    document: {
      addEventListener() {}, body: element, getElementById: () => element,
      querySelector: () => element,
    },
    Home: { render(entries, data) { assert.equal(data, overview); } },
    fetch: async url => {
      requests.push(url);
      if (url === 'data/overview.json') return { ok: true, json: async () => overview };
      return { ok: false, status: 503 };
    },
  };
  const app = vm.runInNewContext(source + '\nApp', ctx);
  app._bindHelp = app._bindNavigation = app.showView = () => {};
  await app.start();
  assert.deepEqual(requests, ['data/overview.json']);
  const loading = app.commitSearch(element.value);
  element.value = 'schachnovelle';
  await loading;
  assert.deepEqual(requests, ['data/overview.json', 'data/klawiter.json']);
  retry();
  assert.equal(location.hash, 'records&q=schachnovelle');
});

test('public counts equal the pages and evidence shown by the full reader', () => {
  const app = vm.runInNewContext(source + '\nApp', {
    window: { location: {} }, document: { addEventListener() {} },
  });
  const data = JSON.parse(fs.readFileSync(path.join(docs, 'data/klawiter.json'), 'utf8'));
  const entries = data.entries.filter(entry => app.admitsRecord(entry));
  const types = {};
  let values = 0;
  for (const entry of entries) {
    types[entry.entryType] = (types[entry.entryType] || 0) + 1;
    for (const group of Object.values(entry.fieldEvidence || {})) {
      if (Array.isArray(group)) values += group.filter(v => Number.isInteger(v?.textStart)).length;
    }
  }
  const { publications, pages } = data._meta.publicationCoverage;
  assert.deepEqual(overview, { pages: entries.length, types, values, coverage: { publications, pages } });
});
