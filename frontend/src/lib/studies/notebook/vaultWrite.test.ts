// @vitest-environment node
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { readExternalChanges, writeVault } from './vaultWrite';

const note = { id: 'walk', title: 'Walking makes room for thought', body: 'A walk is not a delay.' };
let dir = '';

/** The notes we wrote, without the index file that tracks them. */
async function notes(dir: string): Promise<string[]> {
	const { readdir } = await import('node:fs/promises');
	return (await readdir(dir)).filter((name) => name.endsWith('.md')).sort();
}

beforeEach(async () => {
	dir = await mkdtemp(join(tmpdir(), 'tdt-vault-'));
});
afterEach(async () => {
	await rm(dir, { recursive: true, force: true });
});

describe('writing the vault', () => {
	it('creates one file per note, named after its title', async () => {
		const result = await writeVault(dir, [note]);
		expect(result.created).toEqual(['walking-makes-room-for-thought.md']);
		const written = await readFile(join(dir, 'walking-makes-room-for-thought.md'), 'utf8');
		expect(written).toContain('id: walk');
		expect(written).toContain('A walk is not a delay.');
	});

	it('skips an unchanged note and rewrites an edited one', async () => {
		await writeVault(dir, [note]);
		const again = await writeVault(dir, [note]);
		expect(again.skipped).toEqual(['walking-makes-room-for-thought.md']);
		expect(again.written).toEqual([]);

		const edited = await writeVault(dir, [{ ...note, body: 'Edited on the second pass.' }]);
		expect(edited.written).toEqual(['walking-makes-room-for-thought.md']);
		expect(await readFile(join(dir, 'walking-makes-room-for-thought.md'), 'utf8')).toContain('Edited on the second pass.');
	});

	it('leaves no temporary file behind', async () => {
		await writeVault(dir, [note]);
		const { readdir } = await import('node:fs/promises');
		expect((await readdir(dir)).filter((name) => name.endsWith('.tmp'))).toEqual([]);
	});

	it('follows a rename through the links that point at the old title', async () => {
		const linking = { id: 'stop', title: 'A stopping point', body: 'See [[Walking makes room for thought]].' };
		await writeVault(dir, [linking], new Map([['Walking makes room for thought', 'Walking makes room']]));
		expect(await readFile(join(dir, 'a-stopping-point.md'), 'utf8')).toContain('See [[Walking makes room]].');
	});

	it('removes the file of a note that was deleted', async () => {
		await writeVault(dir, [note, { id: 'stop', title: 'A stopping point', body: 'Here.' }]);
		const result = await writeVault(dir, [note]);
		expect(result.removed).toEqual(['a-stopping-point.md']);
		expect(await notes(dir)).toEqual(['walking-makes-room-for-thought.md']);
	});

	it('removes the old file when a note is renamed onto a new filename', async () => {
		await writeVault(dir, [note]);
		const renamed = await writeVault(dir, [{ ...note, title: 'Walking makes room' }]);
		expect(renamed.removed).toEqual(['walking-makes-room-for-thought.md']);
		expect(renamed.created).toEqual(['walking-makes-room.md']);
	});

	it('a one-note save leaves the rest of the vault alone', async () => {
		await writeVault(dir, [note, { id: 'stop', title: 'A stopping point', body: 'Here.' }]);
		const result = await writeVault(dir, [{ ...note, body: 'Edited alone.' }], new Map(), false);
		expect(result.removed).toEqual([]);
		expect(await notes(dir)).toEqual(['a-stopping-point.md', 'walking-makes-room-for-thought.md']);
	});

	it('a one-note save still clears the old file of a rename', async () => {
		await writeVault(dir, [note]);
		const result = await writeVault(dir, [{ ...note, title: 'Walking makes room' }], new Map(), false);
		expect(result.removed).toEqual(['walking-makes-room-for-thought.md']);
		expect(result.created).toEqual(['walking-makes-room.md']);
	});

	it('never removes a file it did not write', async () => {
		await writeFile(join(dir, 'diary.md'), 'mine', 'utf8');
		await writeFile(join(dir, 'notes-on-a-book.md'), '---\ntitle: mine\n---\n\nkept', 'utf8');
		const result = await writeVault(dir, [note]);
		expect(result.removed).toEqual([]);
		expect(await notes(dir)).toEqual(['diary.md', 'notes-on-a-book.md', 'walking-makes-room-for-thought.md']);
	});

	it('never overwrites a file that was edited outside the app', async () => {
		await writeVault(dir, [note]);
		const outside = '---\ntype: note\nid: walk\n---\n\nEdited in Obsidian.\n';
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), outside, 'utf8');

		const result = await writeVault(dir, [{ ...note, body: 'Edited in the app.' }]);
		expect(result.conflicts).toHaveLength(1);
		expect(result.conflicts[0].conflictPath).toMatch(/^walking-makes-room-for-thought \(conflict .+\)\.md$/);
		// The outside edit is untouched; our version sits beside it.
		expect(await readFile(join(dir, 'walking-makes-room-for-thought.md'), 'utf8')).toBe(outside);
		const conflict = await readFile(join(dir, result.conflicts[0].conflictPath), 'utf8');
		expect(conflict).toContain('Edited in the app.');
	});

	it('keeps a conflict copy when the note is later deleted', async () => {
		await writeVault(dir, [note]);
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), 'outside edit', 'utf8');
		const conflicted = await writeVault(dir, [{ ...note, body: 'App version.' }]);
		const conflictPath = conflicted.conflicts[0].conflictPath;

		await writeVault(dir, []);
		expect(await notes(dir)).toContain(conflictPath);
	});

	it('overwrites a changed file only when you force it', async () => {
		await writeVault(dir, [note]);
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), 'outside edit', 'utf8');
		const mine = { ...note, body: 'I keep mine.' };

		const forced = await writeVault(dir, [mine], new Map(), false, new Set(['walk']));
		expect(forced.conflicts).toEqual([]);
		expect(forced.written).toEqual(['walking-makes-room-for-thought.md']);
		expect(await readFile(join(dir, 'walking-makes-room-for-thought.md'), 'utf8')).toContain('I keep mine.');
	});

	it('takes the conflict copy away once you resolve the note', async () => {
		await writeVault(dir, [note]);
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), 'outside edit', 'utf8');
		const conflicted = await writeVault(dir, [{ ...note, body: 'App version.' }]);
		const conflictPath = conflicted.conflicts[0].conflictPath;
		expect(await notes(dir)).toContain(conflictPath);

		const resolved = await writeVault(dir, [{ ...note, body: 'App version.' }], new Map(), false, new Set(['walk']));
		expect(resolved.resolved).toEqual([conflictPath]);
		// Nothing left over to confuse you: one note, one file.
		expect(await notes(dir)).toEqual(['walking-makes-room-for-thought.md']);
	});

	it('leaves a conflict copy alone until that note is resolved', async () => {
		await writeVault(dir, [note, { id: 'stop', title: 'A stopping point', body: 'Here.' }]);
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), 'outside edit', 'utf8');
		const conflicted = await writeVault(dir, [{ ...note, body: 'App version.' }, { id: 'stop', title: 'A stopping point', body: 'Here.' }]);
		const conflictPath = conflicted.conflicts[0].conflictPath;

		// Writing a different note must not sweep away an unresolved conflict.
		await writeVault(dir, [{ id: 'stop', title: 'A stopping point', body: 'Edited.' }], new Map(), false, new Set(['stop']));
		expect(await notes(dir)).toContain(conflictPath);
	});

	it('reports what changed outside the app', async () => {
		await writeVault(dir, [note]);
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), 'outside edit', 'utf8');
		const changes = await readExternalChanges(dir);
		expect(changes).toHaveLength(1);
		expect(changes[0].id).toBe('walk');
		expect(changes[0].content).toBe('outside edit');
	});

	it('adopts a file it wrote before the index existed', async () => {
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), '---\ntype: note\nid: walk\n---\n\nOlder copy.\n', 'utf8');
		const result = await writeVault(dir, [note]);
		expect(result.conflicts).toEqual([]);
		expect(result.written).toEqual(['walking-makes-room-for-thought.md']);
	});

	it('resolves a rename made in another app without a conflict copy', async () => {
		await writeVault(dir, [note]);
		const { rename } = await import('node:fs/promises');
		await rename(join(dir, 'walking-makes-room-for-thought.md'), join(dir, 'walking-renamed-in-obsidian.md'));

		const result = await writeVault(dir, [{ ...note, title: 'Walking renamed in Obsidian' }]);
		expect(result.conflicts).toEqual([]);
		// One note, one file: the old name is pruned because it carries our id.
		expect(await notes(dir)).toEqual(['walking-renamed-in-obsidian.md']);
	});

	it('does not touch a renamed file that was also edited by hand', async () => {
		await writeVault(dir, [note]);
		const { rename } = await import('node:fs/promises');
		await rename(join(dir, 'walking-makes-room-for-thought.md'), join(dir, 'walking-renamed-in-obsidian.md'));
		await writeFile(join(dir, 'walking-renamed-in-obsidian.md'), 'edited by hand', 'utf8');

		// The hand-edited file has an id but no index entry at this path: it is not
		// ours to overwrite, so our version takes the conflict route instead.
		const result = await writeVault(dir, [{ ...note, title: 'Walking renamed in Obsidian' }]);
		expect(result.conflicts).toHaveLength(1);
		expect(await readFile(join(dir, 'walking-renamed-in-obsidian.md'), 'utf8')).toBe('edited by hand');
	});

	it('treats a same-named file from someone else as a conflict', async () => {
		const foreign = '---\ntitle: mine\n---\n\nkept';
		await writeFile(join(dir, 'walking-makes-room-for-thought.md'), foreign, 'utf8');
		const result = await writeVault(dir, [note]);
		expect(result.conflicts).toHaveLength(1);
		expect(await readFile(join(dir, 'walking-makes-room-for-thought.md'), 'utf8')).toBe(foreign);
	});

	it('does not overwrite a file it did not write', async () => {
		await writeFile(join(dir, 'diary.md'), 'mine', 'utf8');
		await writeVault(dir, [note]);
		expect(await readFile(join(dir, 'diary.md'), 'utf8')).toBe('mine');
	});
});
