import { expect, it } from 'vitest';
import { mkdtemp, mkdir, rm, symlink, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { assertSnapshotStable, fingerprintTree } from '../../../scripts/reader-audit-snapshot.mjs';

it('binds paths and contents but ignores private generated caches', async () => {
  const root = await mkdtemp(join(tmpdir(), 'reader-tree-'));
  try {
    await mkdir(join(root, 'src'));
    await writeFile(join(root, 'src', 'reader.js'), 'original');
    const initial = await fingerprintTree(root);
    await mkdir(join(root, '.svelte-kit'));
    await writeFile(join(root, '.svelte-kit', 'generated'), 'cache');
    expect(await fingerprintTree(root)).toBe(initial);
    await writeFile(join(root, 'src', 'reader.js'), 'changed');
    expect(await fingerprintTree(root)).not.toBe(initial);
  } finally { await rm(root, { recursive: true, force: true }); }
});

it('refuses a renderer copied while the source changed', () => {
  expect(() => assertSnapshotStable('before', 'after', 'before')).toThrow('changed');
  expect(() => assertSnapshotStable('same', 'same', 'different')).toThrow('changed');
  expect(() => assertSnapshotStable('same', 'same', 'same')).not.toThrow();
});

it('refuses a snapshot whose symlink escapes to mutable files', async () => {
  const root = await mkdtemp(join(tmpdir(), 'reader-tree-'));
  try {
    await symlink(tmpdir(), join(root, 'outside'));
    await expect(fingerprintTree(root)).rejects.toThrow('escapes');
  } finally { await rm(root, { recursive: true, force: true }); }
});
