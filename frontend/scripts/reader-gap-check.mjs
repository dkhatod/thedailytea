#!/usr/bin/env node
/**
 * Plan-half reader-gap check: compare a frozen plan with a reference plan, without a browser.
 *
 * The browser-driven snapshot/historical modes measured the legacy PlacedSheet renderer and
 * were retired with it; the curated page plan is drawn by CuratedPage and is covered by the
 * reader/print tests. This CLI keeps the plan half's mechanical invariants and the editorial
 * report, with provenance for the tree it read.
 */
import { readFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { checkPlan } from './reader-gap-plan.mjs';
import { editorialReport } from './reader-gap-editorial.mjs';
import { binding } from './reader-gap-provenance.mjs';

const argv = process.argv.slice(2);
const [input, shape, pass, origin, mode, reference, ...extraArgs] = argv;
if (!input || !['a4', 'phone'].includes(shape) || !['estimate', 'measured'].includes(pass) || !origin ||
    mode !== '--reference' || !reference || extraArgs.length) {
  console.error('Usage: node scripts/reader-gap-check.mjs PLAN.json <a4|phone> <estimate|measured> LOCAL_ORIGIN --reference PLAN.json');
  process.exit(2);
}
const host = new URL(origin);
if (!['localhost', '127.0.0.1', '[::1]'].includes(host.hostname)) {
  console.error('Only a local development origin may be stated.');
  process.exit(2);
}

function planScopeName(file) {
  const base = path.basename(file).replace(/\.json$/, '');
  const shaped = new RegExp(`^(.*?)-?(${shape})$`).exec(base);
  if (/^plan-/.test(base)) return path.basename(path.dirname(file));
  return shaped?.[1] || base;
}

function verdictOf(mechanical, unmeasured = []) {
  if (mechanical.findings.length) return 'fail';
  const blind = unmeasured.length > 0 ||
    mechanical.notes.some((note) => /unmeasured|unstated/.test(note.code));
  return blind ? 'incomplete' : 'mechanical-clear';
}

const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');

try {
  const before = await binding(root);
  const bytes = await readFile(input);
  const plan = JSON.parse(bytes.toString());
  if (!Array.isArray(plan.pages) || !plan.pages.length) throw new Error('plan has no pages');
  if (plan.geometry?.format && plan.geometry.format !== shape) throw new Error('shape does not match the plan');
  const referencePlan = JSON.parse((await readFile(reference)).toString());
  const referenceDigest = digest(await readFile(reference));
  const match = digest(bytes) === referenceDigest;
  const scopeName = planScopeName(input);
  const referenceName = planScopeName(reference);
  const mechanical = checkPlan(plan, { name: scopeName, shape, reference: referencePlan, referenceName });
  const result = {
    overall: match ? 'incomplete' : 'stale',
    header: { revision: before.head, working_tree_dirty: before.dirty_paths.length > 0,
      plan_sha256: digest(bytes), reference_plan_sha256: referenceDigest,
      material_sha256: plan.material_sha256 ?? null, shape, pass,
      pass_source: 'caller-supplied, not independently verified' },
    provenance: { plan: match ? 'match' : 'mismatch', reference: 'caller-selected, currentness unverified', renderer: 'unverified' },
    mechanical: { ...mechanical, unmeasured_pages: [], verdict: verdictOf(mechanical) },
    editorial: editorialReport(plan, { name: scopeName, shape }),
    pages: [],
    note: match ? 'The plan matches the selected reference, but the reader renderer is not bound. No current-build findings were produced.' :
      'The plan differs from the selected reference. No current-build findings were produced.'
  };
  console.log(JSON.stringify(result, null, 2));
  process.exit(mechanical.findings.length ? 1 : 2);
} catch (error) {
  console.error(`Reader gap check incomplete: ${error instanceof Error ? error.message : String(error)}`);
  process.exitCode = 2;
}
