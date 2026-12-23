const test = require('node:test');
const assert = require('node:assert/strict');
const { key, patches, problem, preview, ranges } = require('../docs/js/title-review.js');
const { publications } = require('../docs/data/publications/4376.json');
const { id, sourceSlice } = publications[0];
const item = {
  pageId: 4376, publicationId: id, teiId: 'SZDKLA.4376.1', sourceSha256: sourceSlice.sha256,
  passage: '[1943]: Skoglunds Bokförlag, Stockholm\n\nSchack, Amok och andra noveller [Schachnovelle, Der Amokläufer und andere Novellen].',
  suggestion: 'Schack, Amok och andra noveller',
};

test('a title must appear exactly once, including overlapping matches', () => {
  assert.equal(problem(item.passage, item.suggestion), '');
  for (const text of ['', ' ', 'Schack ', 'schack', 'Amok']) assert.ok(problem(item.passage, text));
  assert.ok(problem('aaa', 'aa'));
});

test('a proposal is distinct from an overlapping editorial selection', () => {
  const { passage, suggestion } = item;
  const initial = ranges(passage, suggestion, suggestion);
  assert.equal(initial.some(part => part.title), false);
  assert.equal(initial.find(part => part.proposed).text, suggestion);
  const selected = ranges(passage, 'Schack', suggestion);
  assert.equal(selected.map(part => part.text).join(''), passage);
  assert.equal(selected.find(part => part.title && part.proposed).text, 'Schack');
  assert.equal(selected.filter(part => part.proposed).map(part => part.text).join(''), suggestion);
});

test('preview and download only accept titles, even for the same publication', () => {
  const extent = { ...item, field: 'extent', issue: 'volume-extent' };
  assert.notEqual(key(extent), key(item));
  assert.notEqual(key(extent), key({ ...extent, issue: 'another finding' }));
  const saved = new Map([[key(extent), { state: 'confirmed', title: item.suggestion, date: new Date().toISOString() }]]);
  assert.deepEqual(patches([item, extent], saved).patches, []);
  assert.equal(preview(extent, item.suggestion), '');
  assert.equal(preview({ ...item, teiLevel: 'm' }, item.suggestion), `<title level="m">${item.suggestion}</title>`);
});

test('export binds explicit confirmation to one publication and source revision', () => {
  const saved = new Map();
  const date = new Date().toISOString();
  const decision = { title: item.suggestion, date };
  assert.deepEqual(patches([item], saved).patches, []);
  for (const state of ['deferred', 'reviewed', 'proposed', undefined]) {
    saved.set(key(item), { state, ...decision });
    assert.deepEqual(patches([item], saved).patches, []);
  }
  saved.set(key(item), { state: 'confirmed', ...decision });
  assert.deepEqual(patches([item], saved), { titlePatchVersion: 1, patches: [{
    pageId: 4376, publicationId: id, teiId: item.teiId, sourceSha256: sourceSlice.sha256,
    field: 'title', action: 'add', oldValue: null, newValue: item.suggestion,
    source: 'human', edited_by: 'Editor (SZD)', edited_at: date,
  }] });
  for (const change of [{ passage: '' }, { sourceSha256: '' }, { teiId: '' }, { publicationId: '' }]) {
    assert.deepEqual(patches([{ ...item, ...change }], saved).patches, []);
  }
});
