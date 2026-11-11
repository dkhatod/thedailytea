/**
 * What a number was measured through.
 *
 * A measurement without its provenance is a sample of an unknown population. Tonight one flaky
 * reading had two possible causes — a layout race and a tree that changed under the run — and the
 * only way to tell them apart is to record, beside the number, what the number passed through: the
 * commit, the paths that were dirty, and the digest of every module in the audit and of the reader
 * that drew the sheet.
 *
 * `binding` returns that record. It is read twice by a run — before and after the browser work — and
 * `moved` names the difference, so a run whose own sources changed under it says so instead of
 * quietly reporting numbers from two populations.
 */
import { createHash } from 'node:crypto';
import { readFile, readdir } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import path from 'node:path';

/** The audit's own modules: every number the harness prints came out of one of these. */
const AUDIT_MODULES = [
  'frontend/scripts/reader-gap-check.mjs',
  'frontend/scripts/reader-gap-core.mjs',
  'frontend/scripts/reader-gap-plan.mjs',
  'frontend/scripts/reader-gap-editorial.mjs',
  'frontend/scripts/reader-audit-snapshot.mjs',
  'frontend/scripts/reader-gap-provenance.mjs'
];

/** The reader surface: the route that pins a plan and the components that draw a sheet from it. */
const READER_SURFACE = ['frontend/src/routes/workbench/plan/+page.svelte', 'frontend/src/lib/reader'];

const digest = (bytes) => createHash('sha256').update(bytes).digest('hex');

async function filesUnder(root, relative) {
  const absolute = path.join(root, relative);
  const stat = await readdir(absolute, { withFileTypes: true }).catch(() => null);
  if (!stat) return [relative];
  const found = [];
  for (const entry of stat) {
    if (entry.name.endsWith('.test.ts') || entry.name === 'node_modules') continue;
    const nested = `${relative}/${entry.name}`;
    if (entry.isDirectory()) found.push(...await filesUnder(root, nested));
    else if (/\.(svelte|ts|mjs|js)$/.test(entry.name)) found.push(nested);
  }
  return found;
}

/**
 * One record of the tree a run stands on.
 *
 * `dirty_paths` is `git status --porcelain` as paths, because "dirty" alone does not say whether the
 * dirt is the reader that drew the sheet. `moving` is true when a dirty path is one of the modules
 * the numbers passed through: then the digests below are the only account of what was read.
 */
export async function binding(root) {
  const head = execFileSync('git', ['rev-parse', 'HEAD'], { cwd: root, encoding: 'utf8' }).trim();
  const dirtyPaths = execFileSync('git', ['status', '--porcelain'], { cwd: root, encoding: 'utf8' })
    .split('\n').filter(Boolean).map((line) => line.slice(3).trim()).filter(Boolean);
  const names = [...new Set([...AUDIT_MODULES, ...(await Promise.all(
    READER_SURFACE.map((relative) => filesUnder(root, relative))))].flat())].sort();
  const modules = {};
  for (const relative of names) {
    modules[relative] = await readFile(path.join(root, relative)).then(digest).catch(() => null);
  }
  const tree = digest(JSON.stringify({ head, modules }));
  const moving = dirtyPaths.filter((one) => one in modules);
  return { head, tree, modules, dirty_paths: dirtyPaths, moving };
}

/** What changed between two bindings of one run: the head, and each module that is not the same. */
export function movedSince(before, after) {
  if (!before || !after) return null;
  const changed = Object.keys(after.modules).filter((one) => before.modules[one] !== after.modules[one]);
  return { head: before.head === after.head ? null : { before: before.head, after: after.head }, modules: changed };
}
