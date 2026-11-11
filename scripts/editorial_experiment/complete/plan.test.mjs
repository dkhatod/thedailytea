import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { pages, imageVariants, sourceKeys } from './plan.mjs';
import { checkCoverage } from '../model.mjs';

const scenario = JSON.parse(await readFile(new URL('../../composition_workbench/scenarios/harbour-issue.json', import.meta.url), 'utf8'));

test('the edition keeps every fictional source block once and in story order', () => {
  assert.deepEqual(checkCoverage(scenario.items, sourceKeys(pages)), []);
  assert.ok(pages.every(page => new Set(page.map(slot => slot.item)).size >= 2));
});

test('no story part leaves a subheading behind', () => {
  const byId = new Map(scenario.items.map(item => [item.id, item]));
  for (const page of pages) for (const slot of page) {
    const body = byId.get(slot.item).body;
    assert.notEqual(body[slot.end].kind, 'heading', `${slot.item}:${slot.end} ends a part with a subheading`);
  }
});

test('the information graphic is grounded in the selected fictional source', async () => {
  const scenario = JSON.parse(await readFile(new URL('../../composition_workbench/scenarios/harbour-issue.json', import.meta.url), 'utf8'));
  const survey = scenario.items.find(item => item.id === 'front-lead').body[5].text;
  const svg = await readFile(new URL('./survey.svg', import.meta.url), 'utf8');
  assert.match(survey, /forty seconds longer/);
  assert.match(survey, /roughly doubled/);
  assert.match(svg, />40</);
  assert.match(svg, /Roughly twice/);
  const tide = scenario.items.find(item => item.id === 'tide-study').body[5].text;
  assert.match(tide, /1962.*1998/);
  assert.match(tide, /height of the instrument above the water/);
});

test('the photograph and information graphic have distinct disclosed treatments', () => {
  assert.equal(imageVariants.length, 2);
  assert.notEqual(imageVariants[0].src, imageVariants[1].src);
  assert.ok(imageVariants.every(image => image.alt && image.credit && image.label));
  assert.equal(imageVariants[1].fit, 'contain');
});
