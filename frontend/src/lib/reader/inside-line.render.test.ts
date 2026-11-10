import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { WIDE_LINE } from '../server/fixtures';
import { pageBox, placedPages } from '../layout/page';
import PlacedSheet from './PlacedSheet.svelte';

/**
 * The index line is the row the composer charged (`INSIDE_ROWS`), and the
 * reader adds nothing to it. The lead token was a probe for the old composer's
 * page 1 (docs/studies/production-t5c.md); it also gave the row a second reason
 * to clip, so it is gone until the overhaul designs page 1 (production-t5e).
 *
 * `wideline` (`lib/server/fixtures.ts`) is the columns edition with the long
 * section names: the row is the one that used to need a rescue.
 */
function line(): string {
	const box = pageBox(WIDE_LINE)!;
	const body = render(PlacedSheet, {
		props: {
			page: placedPages(WIDE_LINE)[0],
			edition: WIDE_LINE,
			width: 794,
			height: 1123,
			columns: box.columns,
			gutter: box.gutter_px,
			rows: box.rows,
			rowPx: box.row_px,
			x: 0,
			y: 0
		}
	}).body;
	const found = /<p\b[^>]*\bdata-inside-line[^>]*>/s.exec(body);
	expect(found).not.toBeNull();
	const tag = found![0];
	const klass = /class="([^"]*)"/.exec(tag);
	expect(klass).not.toBeNull();
	return klass![1];
}

describe('the index line', () => {
	it('draws nothing the composer did not charge', () => {
		// A token the composer did not charge can only be paid for by a section
		// entry, and an entry is what the reader navigates by.
		expect(line()).not.toMatch(/lead-token/);
	});

	it('never clips a section entry', () => {
		// No overflow rule on the row: a row that does not fit takes the height
		// it needs and the composer hears about it, rather than hiding a
		// section in silence (production-t5e, first gap).
		expect(line()).not.toMatch(/overflow-(hidden|clip)/);
	});
});
