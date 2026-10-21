import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { DEMO } from '../server/fixtures';
import PlacedSheet from './PlacedSheet.svelte';
import Reader from './Reader.svelte';
import { placedPages, pageBox } from '../layout/page';
import type { Edition, EditionItem } from '../layout/types';

function item(over: Partial<EditionItem> & Pick<EditionItem, 'position' | 'title'>): EditionItem {
	return {
		sectionKey: 'front',
		type: 'article',
		url: null,
		publishedAt: null,
		source: 'Local news desk',
		reasons: [],
		...over
	} as EditionItem;
}

const SPLIT: Edition = {
	...DEMO,
	pageCount: 2,
	geometry: {
		page: 'a4',
		columns: 12,
		gutterPx: 12,
		widthPx: 794,
		heightPx: 1123,
		contentWidthPx: 674,
		contentHeightPx: 987
	},
	typeSpec: { family: 'source-serif-4', weight: 400, sizePx: 17, leadingPx: 26, columnPx: 320 },
	items: [
		item({
			position: 0,
			title: 'Local model beats frontier',
			body: [
				{ kind: 'paragraph', text: 'HEAD-BLOCK-ONE' },
				{ kind: 'paragraph', text: 'HEAD-BLOCK-TWO' }
			],
			placement: {
				page: 'A1',
				row: 6,
				col: 0,
				colSpan: 12,
				rowSpan: 20,
				lines: 20,
				blockKey: 'lead',
				role: 'main',
				part: 1,
				parts: 2,
				blockStart: 0,
				blockEnd: 1,
				continuesOnPage: 'A2',
				continuedFromPage: null
			}
		}),
		item({
			position: 1,
			title: 'Local model beats frontier',
			body: [
				{ kind: 'paragraph', text: 'HEAD-BLOCK-ONE' },
				{ kind: 'paragraph', text: 'HEAD-BLOCK-TWO' },
				{ kind: 'paragraph', text: 'TAIL-BLOCK-THREE' }
			],
			placement: {
				page: 'A2',
				row: 0,
				col: 0,
				colSpan: 12,
				rowSpan: 10,
				lines: 10,
				blockKey: 'lead',
				role: 'main',
				part: 2,
				parts: 2,
				blockStart: 2,
				blockEnd: 2,
				continuesOnPage: null,
				continuedFromPage: 'A1'
			}
		})
	]
};

function sheet(key: string, edition: Edition = SPLIT) {
	const page = placedPages(edition).find((candidate) => candidate.key === key)!;
	const grid = pageBox(edition)!;
	return render(PlacedSheet, {
		props: {
			page,
			edition,
			width: 794,
			height: 1123,
			columns: grid.columns,
			gutter: grid.gutter_px,
			rows: grid.rows,
			rowPx: grid.row_px,
			x: 0,
			y: 0
		}
	}).body;
}

describe('a page drawn from the stored grid', () => {
	it('prints the section band beneath the nameplate on new editions', () => {
		const edition: Edition = {
			...SPLIT,
			composerVersion: '3',
			items: SPLIT.items.map((entry) => entry.placement?.page === 'A1'
				? { ...entry, placement: { ...entry.placement, row: 10 } }
				: entry)
		};
		const html = sheet('A1', edition);
		expect(html).toContain('grid-row: 7 / span 4');
		expect(html).toContain('front');
	});

	it('prints the nameplate on the page the paper starts on', () => {
		expect(sheet('A1')).toContain(SPLIT.paperName);
	});

	it('prints only the text this part names', () => {
		const first = sheet('A1');
		expect(first).toContain('HEAD-BLOCK-ONE');
		expect(first).toContain('HEAD-BLOCK-TWO');
		expect(first).not.toContain('TAIL-BLOCK-THREE');
	});

	it('gives a continuation its tail text and no second headline', () => {
		const second = sheet('A2');
		expect(second).toContain('TAIL-BLOCK-THREE');
		expect(second).not.toContain('HEAD-BLOCK-ONE');
		expect(second).not.toContain('story-headline');
	});

	it('never hides an overflowing story inside its cell', () => {
		expect(sheet('A1')).not.toMatch(/class="[^"]*overflow-hidden[^"]*"[^>]*data-item=/);
	});

	it('positions the block on the grid the composer measured', () => {
		// row 6 is the seventh CSS line, and the span is the measured height
		expect(sheet('A1')).toMatch(/grid-row: 7 \/ span 20/);
	});

	it('prints the jump line from the stored pointer', () => {
		expect(sheet('A1')).toContain('Continued on page A2');
		expect(sheet('A2')).toContain('Continued from page A1');
	});
});

describe('the edition without JavaScript', () => {
	it('still renders every story on the server', () => {
		const markup = render(Reader, {
			props: {
				data: { slug: 'demo', edition: DEMO, previous: null, next: null, editions: [], hasMore: false }
			}
		}).body;
		const titles = DEMO.items.map((entry) => entry.title).filter((title): title is string => !!title);
		expect(titles.length).toBeGreaterThan(0);
		for (const title of titles) expect(markup).toContain(title);
	});
});
