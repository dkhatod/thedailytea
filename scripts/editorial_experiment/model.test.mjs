import test from 'node:test';
import assert from 'node:assert/strict';
import { sequencePages, checkCoverage } from './model.mjs';

test('interrupts an unfinished lead with the next story and then resumes it', () => {
  const pages = sequencePages([['a1', 'a2', 'a3'], ['b1', 'b2'], ['c1']]);
  assert.deepEqual(pages, ['a1', 'b1', 'b2', 'a2', 'a3', 'c1']);
});

test('does not claim an interruption if the lead fits on one page', () => {
  assert.deepEqual(sequencePages([['a1'], ['b1'], ['c1']]), ['a1', 'b1', 'c1']);
});

test('coverage catches omissions, duplicates and reversed story blocks', () => {
  const source = [{ id: 'a', body: [{}, {}, {}] }, { id: 'b', body: [{}] }];
  assert.deepEqual(checkCoverage(source, ['a:0', 'a:1', 'b:0', 'a:2']), []);
  assert.ok(checkCoverage(source, ['a:0', 'a:2', 'b:0']).length);
  assert.ok(checkCoverage(source, ['a:0', 'a:1', 'a:1', 'a:2', 'b:0']).length);
  assert.ok(checkCoverage(source, ['a:1', 'a:0', 'a:2', 'b:0']).length);
});
