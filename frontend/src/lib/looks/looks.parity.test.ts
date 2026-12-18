/**
 * The looks fixture and the render vocabulary name the same looks (design §14 T2).
 *
 * `backend/app/composition/look_catalogue.py` was the backend table this test used to
 * read; ADR-0088 amendment 38 deleted that table with the legacy composer. What is
 * live now is the frontend's closed vocabulary: the looks fixture is the stored data
 * the reader tests draw, so a look the fixture carries that LOOK_NAMES cannot print
 * fails here instead of silently drawing a plain fallback.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { ENTRY_LOOKS, LOOK_NAMES } from './index';

const FIXTURE = fileURLToPath(
	new URL('../server/fixtures/looks-edition-no1.json', import.meta.url)
);

/** Every `display.look` the looks fixture prints. */
function fixtureLookNames(): string[] {
	const edition = JSON.parse(readFileSync(FIXTURE, 'utf8')) as {
		items?: { display?: { look?: string } }[];
	};
	const names = new Set<string>();
	for (const item of edition.items ?? []) {
		if (item.display?.look) names.add(item.display.look);
	}
	return [...names].sort();
}

describe('look vocabulary parity', () => {
	it('reads the looks the fixture prints', () => {
		// A parse that silently found nothing would prove nothing.
		expect(fixtureLookNames().length).toBeGreaterThanOrEqual(4);
		expect(fixtureLookNames()).toContain('agenda');
	});

	it('names every fixture look in the closed vocabulary', () => {
		const unknown = fixtureLookNames().filter(
			(name) => !(LOOK_NAMES as readonly string[]).includes(name)
		);
		expect(unknown).toEqual([]);
	});

	it('keeps the entry looks inside the closed vocabulary', () => {
		for (const look of ENTRY_LOOKS) expect(LOOK_NAMES).toContain(look);
	});
});
