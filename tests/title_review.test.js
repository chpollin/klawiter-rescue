const test = require('node:test');
const assert = require('node:assert/strict');
const { key, patches, problem } = require('../docs/js/title-review.js');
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

test('export binds explicit confirmation to one publication and source revision', () => {
  const saved = new Map();
  const date = new Date().toISOString();
  const decision = { title: item.suggestion, date };
  assert.deepEqual(patches([item], saved).patches, []);
  for (const state of ['deferred', 'proposed', undefined]) {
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
