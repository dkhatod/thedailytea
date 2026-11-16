import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import {
	readVerdicts,
	saveVerdict,
	validVerdict,
	verdictsFile,
	verdictsFor,
	VERDICTS_SCHEMA,
	type VerdictBook
} from './verdicts';

/**
 * The owner's verdict on a feature the editor chose (plan §8.0, "No answer key").
 *
 * He reads an edition and says, one tap per feature, whether he would have featured it. The
 * lanes then read `harness-local/review/verdicts.json`: one line per feature, the newest
 * tap winning, and taking a tap back removes the line. The shape is the manager's:
 * `{edition, item_id, verdict, at}`.
 */
let dir = '';

beforeEach(async () => {
	dir = await mkdtemp(path.join(tmpdir(), 'verdicts-'));
});

afterEach(async () => {
	await rm(dir, { recursive: true, force: true });
});

describe('the verdicts file', () => {
	it('is the file the station writes, beside the notes', () => {
		expect(verdictsFile('/tmp/review')).toBe('/tmp/review/verdicts.json');
	});

	it('is an empty book when nothing has been saved', async () => {
		const book = await readVerdicts(dir);
		expect(book).toEqual({ schema_version: VERDICTS_SCHEMA, verdicts: [] });
	});

	it('is one line per feature, and the newest tap wins', async () => {
		await saveVerdict(dir, {
			edition: 'days-quiet',
			item_id: 'd-quiet-q1',
			verdict: 'right-to-feature'
		});
		const saved = await saveVerdict(dir, {
			edition: 'days-quiet',
			item_id: 'd-quiet-q1',
			verdict: 'would-not-have'
		});
		expect(saved?.verdict).toBe('would-not-have');
		expect(typeof saved?.at).toBe('string');
		const book: VerdictBook = await readVerdicts(dir);
		expect(book.verdicts).toHaveLength(1);
		expect(book.verdicts[0]).toMatchObject({
			edition: 'days-quiet',
			item_id: 'd-quiet-q1',
			verdict: 'would-not-have'
		});
	});

	it('keeps two editions apart, and names them by feature for the page', async () => {
		await saveVerdict(dir, { edition: 'a', item_id: 'x1', verdict: 'right-to-feature' });
		await saveVerdict(dir, { edition: 'b', item_id: 'x1', verdict: 'would-not-have' });
		const book = await readVerdicts(dir);
		expect(verdictsFor(book, 'a')).toMatchObject({ x1: { verdict: 'right-to-feature' } });
		expect(verdictsFor(book, 'b')).toMatchObject({ x1: { verdict: 'would-not-have' } });
		expect(verdictsFor(book, 'c')).toEqual({});
	});

	it('removes a line when the owner takes his tap back', async () => {
		await saveVerdict(dir, { edition: 'a', item_id: 'x1', verdict: 'right-to-feature' });
		const cleared = await saveVerdict(dir, { edition: 'a', item_id: 'x1', verdict: null });
		expect(cleared).toBeNull();
		const book = await readVerdicts(dir);
		expect(book.verdicts).toEqual([]);
	});

	it('writes the whole file every time, sorted, so a reader never sees half of it', async () => {
		await saveVerdict(dir, { edition: 'b', item_id: 'y2', verdict: 'right-to-feature' });
		await saveVerdict(dir, { edition: 'a', item_id: 'x1', verdict: 'would-not-have' });
		const written = JSON.parse(await readFile(verdictsFile(dir), 'utf8'));
		expect(written.schema_version).toBe(VERDICTS_SCHEMA);
		expect(written.verdicts.map((v: { edition: string }) => v.edition)).toEqual(['a', 'b']);
	});

	it('reads a file somebody edited by hand without losing the lines it can read', async () => {
		await writeFile(
			verdictsFile(dir),
			JSON.stringify({
				schema_version: VERDICTS_SCHEMA,
				verdicts: [
					{ edition: 'a', item_id: 'x1', verdict: 'right-to-feature', at: '2026-11-15' },
					{ edition: 'a', item_id: 'x2', verdict: 'maybe', at: '2026-11-15' }
				]
			})
		);
		const book = await readVerdicts(dir);
		expect(book.verdicts.map((v) => v.item_id)).toEqual(['x1']);
	});
});

describe('a verdict the route accepts', () => {
	it('is an edition, a feature and one of the two answers', () => {
		expect(
			validVerdict({ edition: 'days-quiet', item_id: 'd-quiet-q1', verdict: 'right-to-feature' })
		).toBe(true);
		expect(
			validVerdict({ edition: 'days-quiet', item_id: 'd-quiet-q1', verdict: 'would-not-have' })
		).toBe(true);
		expect(validVerdict({ edition: 'days-quiet', item_id: 'd-quiet-q1', verdict: null })).toBe(true);
	});

	it('is refused for anything else: a path, a wrong answer, a missing feature', () => {
		expect(validVerdict(null)).toBe(false);
		expect(validVerdict({})).toBe(false);
		expect(validVerdict({ edition: '../etc', item_id: 'x1', verdict: 'right-to-feature' })).toBe(
			false
		);
		expect(validVerdict({ edition: 'a', item_id: '', verdict: 'right-to-feature' })).toBe(false);
		expect(validVerdict({ edition: 'a', item_id: 'x1', verdict: 'maybe' })).toBe(false);
		expect(validVerdict({ edition: 'a', item_id: 'x1' })).toBe(false);
	});
});
