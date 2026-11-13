/*
 * Opt-in comparison artifact provenance check. A stale or unbound packet is not a current visual
 * comparison. Point to the exact plan the reviewer intends to compare; never guess currentness.
 *
 * COMPARISON_HTML=/absolute/path/compare.html COMPARISON_PLAN=/absolute/path/plan-a4.json \
 * COMPARISON_HEAD=<expected-full-git-sha> node --test frontend/scripts/comparison-provenance.browser.mjs
 *
 * Tests do not rewrite or regenerate the packet. The artifact must name the expected renderer
 * revision, the actual plan SHA-256, and the actual reader screenshot SHA-256 values. These are
 * necessary checks, not proof the screenshot was captured from that plan or revision.
 */
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { test } from 'node:test';

const htmlPath = process.env.COMPARISON_HTML;
const planPath = process.env.COMPARISON_PLAN;
const expectedHead = process.env.COMPARISON_HEAD;
const sha = (bytes) => createHash('sha256').update(bytes).digest('hex');
async function inputs() {
  assert.ok(htmlPath && planPath && expectedHead,
    'Set COMPARISON_HTML, COMPARISON_PLAN and COMPARISON_HEAD; unavailable provenance is not a pass.');
  assert.match(expectedHead, /^[a-f0-9]{40}$/i, 'COMPARISON_HEAD must be a full revision');
  return { html: await readFile(htmlPath, 'utf8'), plan: await readFile(planPath) };
}

test('the comparison names the explicitly requested renderer revision and exact plan bytes', async () => {
  const { html, plan } = await inputs();
  const stated = /HEAD\s*(?:<[^>]+>\s*)*([a-f\d]{7,40})/i.exec(html)?.[1];
  assert.ok(stated, 'the comparison must state its renderer HEAD');
  assert.ok(expectedHead.toLowerCase().startsWith(stated.toLowerCase()),
    `stale renderer: comparison ${stated}, requested ${expectedHead}`);
  assert.ok(html.toLowerCase().includes(sha(plan)), 'the comparison must state the supplied plan SHA-256');
});

test('every reader screenshot is present and names its own exact SHA-256', async () => {
  const { html } = await inputs();
  const sources = [...html.matchAll(/\bsrc=["'](shots\/reader-[^"']+)["']/gi)].map((match) => match[1]);
  assert.ok(sources.length, 'the comparison must identify its reader screenshots');
  for (const source of sources) {
    const file = path.resolve(path.dirname(htmlPath), source);
    const digest = sha(await readFile(file));
    assert.ok(html.toLowerCase().includes(digest), `${source} is not bound by its SHA-256 (${digest})`);
  }
});
