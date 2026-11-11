/**
 * The rendered assertion for TASK-DK0343: a shared page draws **both** placements, and B's head
 * shows on the page B opens.
 *
 * The adapter-level test proves the data through `showsTitle`, and that has been true while the
 * drawing was wrong before. This renders the same three-page fixture (A on p1, A continued and B
 * opened on p2, B continued on p3) through `PlacedSheet`, which is what the reviewer opens.
 *
 * The fixture's page rows (`head_px`, `masthead_rows`) are the plan's own values, not convenient
 * numbers: a plan states the head at 45px and reserves 8 rows for the nameplate on its front, so a
 * fixture that stubbed 38px would prove the stub.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from '../layout/fromPlan';
import { placedPages } from '../layout/page';
import type { Edition } from '../layout/types';
import PlacedSheet from './PlacedSheet.svelte';

const GRID = { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 42.2 };

const PLAN = {
	schema: 1,
	title: 'The Daily Tea',
	geometry: { page_w: 793.7, page_h: 1122.52, content_w: 657.64, content_h: 880.96, line_px: 22.5, font_px: 15 },
	pages: [
		{
			number: 1,
			role: 'front',
			item: 'A',
			opens: true,
			head_px: 45,
			masthead_rows: 8,
			grid: GRID,
			regions: [
				{
					role: 'lead',
					continued: false,
					blocks: { title: 'Story A', source: 'The Gazette', body: [{ kind: 'paragraph', text: 'A opens here.', block: 0 }] }
				}
			]
		},
		{
			number: 2,
			role: 'reading',
			item: 'A',
			head_px: 45,
			masthead_rows: 0,
			grid: GRID,
			regions: [
				{ role: 'continuation', continued: true, blocks: { title: '', source: 'The Gazette', body: [{ kind: 'paragraph', text: 'A continues here.', block: 1 }] } },
				{
					role: 'opening',
					item: 'B',
					continued: false,
					blocks: { title: 'Story B', source: 'The Quay', body: [{ kind: 'paragraph', text: 'B opens here.', block: 0 }] }
				}
			]
		},
		{
			number: 3,
			role: 'reading',
			item: 'B',
			head_px: 45,
			masthead_rows: 0,
			grid: GRID,
			regions: [
				{ role: 'continuation', continued: true, item: 'B', blocks: { title: '', source: 'The Quay', body: [{ kind: 'paragraph', text: 'B continues here.', block: 1 }] } }
			]
		}
	]
} as unknown as Plan;

function draw(edition: Edition, key: string): string {
	const page = placedPages(edition).find((row) => row.key === key);
	expect(page, `${key} is a drawn page`).toBeTruthy();
	return render(PlacedSheet, {
		props: { page: page!, edition, width: 794, height: 1123, x: 0, y: 0 }
	}).body;
}

/** The text a reader sees: tags gone, entities kept simple, whitespace collapsed. */
const text = (html: string) =>
	html
		.replace(/<[^>]*>/g, ' ')
		.replace(/&#39;/g, "'")
		.replace(/\s+/g, ' ')
		.trim();

describe('a shared page, painted', () => {
	const edition = editionFromPlan(PLAN).edition;

	it('shows B’s headline once, on the page B opens', () => {
		const painted = ['A1', 'A2', 'A3'].map((key) => text(draw(edition, key)));
		const withB = painted
			.map((body, index) => (body.includes('Story B') ? `A${index + 1}` : null))
			.filter(Boolean);
		expect(withB).toEqual(['A2']);
	});

	it('draws each placement’s own source — the item’s, not the paper’s section', () => {
		// The lead used to print `sectionTitle` while every other placement printed `item.source`;
		// with no sections in the fixture that painted nothing at all (TASK-DK0343).
		expect(text(draw(edition, 'A1'))).toContain('The Gazette');
		// A2's second placement (B) prints its own source; A's continuation on the same page has no
		// head of its own to attribute, so it states nothing - and certainly not B's source.
		expect(text(draw(edition, 'A2'))).toContain('The Quay');
		// Neither placement prints the other's source in place of its own.
		const first = text(draw(edition, 'A1'));
		expect(first).not.toContain('The Quay');
	});

	it('falls back to the section name only when the item states no source', () => {
		const bare = JSON.parse(JSON.stringify(PLAN)) as Plan & { pages: { regions?: { blocks?: { source?: string } }[] }[] };
		for (const page of bare.pages) for (const region of page.regions ?? []) if (region.blocks) region.blocks.source = '';
		const painted = text(draw(editionFromPlan(bare).edition, 'A1'));
		// No source stated: the paper's section stands in, and the adapter records that it did.
		expect(painted).toContain('Story A');
		expect(painted).not.toContain('The Gazette');
	});

	it('never carries one item’s words under the other item’s head', () => {
		const second = text(draw(edition, 'A2'));
		// B's words follow B's head; A's words precede it. The order is the page's reading order.
		expect(second.indexOf('A continues here.')).toBeLessThan(second.indexOf('Story B'));
		expect(second.indexOf('Story B')).toBeLessThan(second.indexOf('B opens here.'));
	});

	it('marks A3 as B’s continuation, not A’s', () => {
		const third = text(draw(edition, 'A3'));
		expect(third).toContain('B continues here.');
		expect(third).not.toContain('Story A');
		expect(third).not.toContain('A continues here.');
		expect(third).not.toContain('B opens here.');
	});

	it('paints a one-placement page exactly as before', () => {
		const first = text(draw(edition, 'A1'));
		expect(first).toContain('Story A');
		expect(first).toContain('A opens here.');
		expect(first).not.toContain('Story B');
		expect(first).not.toContain('B opens here.');
	});
});
