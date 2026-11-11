/**
 * The backend table and the frontend list name the same looks (design §14 T2).
 *
 * The backend `LOOKS` table is the source of truth. This test reads it, so a look
 * added on one side only fails here instead of at render time.
 *
 * **A parse that finds nothing is a failure, not a pass with an empty list.** This
 * test grepped `looks.py` for `LOOKS: Mapping` and kept passing after TASK-DK0266
 * moved the table to `look_catalogue.py`: it parsed no names, compared nothing to
 * nothing, and the drift it exists to catch was unguarded. It now reads the file
 * that defines the table, and `parseLooks` throws when the block holds no entries —
 * or fewer entries than the block's own `Look(` count, which is the same lie told
 * about half a table.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { LOOK_NAMES } from './index';

//: Where the table is defined. `composition/looks.py` only re-exports it.
const BACKEND = fileURLToPath(
	new URL('../../../../backend/app/composition/look_catalogue.py', import.meta.url)
);
const TABLE = 'LOOKS: Mapping[str, Look] = {';

function parseLooks(source: string): string[] {
	const start = source.indexOf(TABLE);
	if (start === -1) {
		throw new Error(`no \`${TABLE}\` in the backend catalogue — the table moved, and this parse sees nothing`);
	}
	const end = source.indexOf('LOOK_NAMES', start);
	if (end === -1) {
		throw new Error('the `LOOKS` block has no end marker (`LOOK_NAMES`)');
	}
	const block = source.slice(start, end);
	const names = [...block.matchAll(/^\s{4}"(\w+)": Look\(/gm)].map((match) => match[1]);
	const declared = block.match(/Look\(/g)?.length ?? 0;
	if (names.length === 0) {
		throw new Error(`parsed 0 looks from \`${TABLE}\` — the shape changed under the parse`);
	}
	if (names.length !== declared) {
		throw new Error(`parsed ${names.length} names for ${declared} \`Look(\` entries — part of the table`);
	}
	return names;
}

function backendLookNames(): string[] {
	return parseLooks(readFileSync(BACKEND, 'utf8'));
}

describe('look registry parity', () => {
	it('reads the backend table', () => {
		// A parse that silently found nothing would prove nothing.
		expect(backendLookNames().length).toBeGreaterThanOrEqual(6);
	});

	it('names the same looks on both sides', () => {
		// The backend's own `LOOK_NAMES` adds "auto", which is the editing verb and not a
		// look, so the comparison is against the table's keys.
		expect([...LOOK_NAMES].sort()).toEqual(backendLookNames().sort());
	});

	it('refuses to parse a table it cannot find', () => {
		// The guard itself, exercised: a source with no table must throw, never return [].
		expect(() => parseLooks('STYLE_LOOKS: Mapping[str, str] = {}\n')).toThrow(/no `LOOKS: Mapping/);
		expect(() => parseLooks(`${TABLE}\n    "story": Other(\n)\nLOOK_NAMES = 1\n`)).toThrow(
			/parsed 0 looks/
		);
	});
});
