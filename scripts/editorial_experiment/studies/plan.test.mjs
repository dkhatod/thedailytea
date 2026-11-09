import test from 'node:test';
import assert from 'node:assert/strict';
import { plans, keysForPlan } from './plan.mjs';
import { checkCoverage } from '../model.mjs';

test('three art directions account for each selected block exactly once', () => {
  const expected = ['front-lead:0','front-lead:1','front-lead:2','front-lead:3','front-lead:4','front-lead:5','front-lead:6','front-lead:7',...Array.from({length:7},(_,i)=>`city-hall:${i}`),...Array.from({length:7},(_,i)=>`tide-study:${i}`),'ferry:0','market:0'].sort();
  assert.equal(plans.length, 3);
  for (const plan of plans) assert.deepEqual(keysForPlan(plan).sort(), expected, plan.id);
});

test('each story keeps its source order, even across an interruption', () => {
  const items = [['front-lead', 8], ['city-hall', 7], ['tide-study', 7], ['ferry', 1], ['market', 1]].map(([id, length]) => ({ id, body: Array.from({ length }) }));
  for (const plan of plans) assert.deepEqual(checkCoverage(items, keysForPlan(plan)), [], plan.id);
  assert.equal(plans[1].pages[1].some(slot => slot.item === 'front-lead'), false);
  assert.equal(plans[1].pages[2].some(slot => slot.item === 'front-lead'), true);
});

test('every edition has four real pages with multiple stories on every page', () => {
  for (const plan of plans) {
    assert.equal(plan.pages.length, 4);
    assert.ok(plan.pages.every(page => new Set(page.map(slot => slot.item)).size >= 2));
  }
});
