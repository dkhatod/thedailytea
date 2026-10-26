// @vitest-environment node
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import { writeVault } from './vaultWrite';

const note = { id: 'walk', title: 'Walking makes room for thought', body: 'A walk is not a delay.' };
let dir = '';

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
		const { readdir } = await import('node:fs/promises');
		expect(await readdir(dir)).toEqual(['walking-makes-room-for-thought.md']);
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
		const { readdir } = await import('node:fs/promises');
		expect((await readdir(dir)).sort()).toEqual(['a-stopping-point.md', 'walking-makes-room-for-thought.md']);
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
		const { readdir } = await import('node:fs/promises');
		expect((await readdir(dir)).sort()).toEqual(['diary.md', 'notes-on-a-book.md', 'walking-makes-room-for-thought.md']);
	});

	it('does not overwrite a file it did not write', async () => {
		await writeFile(join(dir, 'diary.md'), 'mine', 'utf8');
		await writeVault(dir, [note]);
		expect(await readFile(join(dir, 'diary.md'), 'utf8')).toBe('mine');
	});
});
