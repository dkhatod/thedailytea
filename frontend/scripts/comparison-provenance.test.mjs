import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { mkdtemp, rm, writeFile, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { test } from 'node:test';

const checker = path.join(path.dirname(fileURLToPath(import.meta.url)), 'comparison-provenance.browser.mjs');
const digest = (s) => createHash('sha256').update(s).digest('hex');
const head = 'a'.repeat(40);

test('comparison provenance passes bound inputs and rejects stale head, changed plan, and changed capture', async () => {
  const dir = await mkdtemp(path.join(tmpdir(), 'comparison-provenance-'));
  try {
    await mkdir(path.join(dir, 'shots'));
    const plan = path.join(dir, 'plan.json');
    const html = path.join(dir, 'compare.html');
    const image = path.join(dir, 'shots/reader-a4-A1.png');
    await writeFile(plan, 'synthetic plan');
    await writeFile(image, 'synthetic image bytes');
    await writeFile(html, `HEAD <code>${head.slice(0, 8)}</code> ${digest('synthetic plan')} ${digest('synthetic image bytes')} <img src="shots/reader-a4-A1.png">`);
    const run = (revision = head) => {
      const env = { ...process.env, COMPARISON_HTML: html, COMPARISON_PLAN: plan, COMPARISON_HEAD: revision };
      delete env.NODE_TEST_CONTEXT;
      return spawnSync(process.execPath, ['--test', checker], { encoding: 'utf8', env });
    };
    assert.equal(run().status, 0, 'a correctly bound comparison passes');
    assert.equal(run('b'.repeat(40)).status, 1, 'a different expected revision fails');
    await writeFile(plan, 'changed plan');
    assert.equal(run().status, 1, 'changed plan bytes fail');
    await writeFile(plan, 'synthetic plan');
    await writeFile(image, 'changed screenshot');
    assert.equal(run().status, 1, 'changed screenshot bytes fail');
  } finally { await rm(dir, { recursive: true, force: true }); }
});
