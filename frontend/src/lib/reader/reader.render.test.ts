import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { CONTRACT_EDITION, DEMO } from '../server/fixtures';
import PlacedSheet from './PlacedSheet.svelte';
import Reader from './Reader.svelte';
import ReaderChrome from './ReaderChrome.svelte';
import SheetGallery from './SheetGallery.svelte';
import CoverPage from './CoverPage.svelte';
import { placedPages, pageBox, type DrawnPage } from '../layout/page';
import type { Edition, EditionItem, PageBox } from '../layout/types';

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
		columns: 1,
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

	it('prints the index line in the row the composer charged for it', () => {
		// Two sections, and the index row sits between nameplate and band. The
		// line names the letter each section printed at, never the expected one.
		const edition: Edition = {
			...SPLIT,
			pageCount: 3,
			composerVersion: '3',
			layout: {
				schema: 1,
				name: 'The Daily',
				sections: [
					{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
					{ key: 'more', title: 'More', span: 12, style: 'story' }
				]
			},
			items: [
				...SPLIT.items.map((entry) => entry.placement
					? {
							...entry,
							placement: {
								...entry.placement,
								row: entry.placement.page === 'A1' ? entry.placement.row + 3 : entry.placement.row
							}
						}
					: entry),
				item({
					position: 2,
					title: 'SECOND-SECTION',
					sectionKey: 'more',
					placement: {
						page: 'B1',
						row: 2,
						col: 0,
						colSpan: 12,
						rowSpan: 8,
						lines: 8,
						blockKey: 'lead',
						role: 'main',
						part: 1,
						parts: 1,
						blockStart: 0,
						blockEnd: 1,
						continuesOnPage: null,
						continuedFromPage: null
					}
				})
			]
		};
		const html = sheet('A1', edition);
		expect(html).toContain('grid-row: 7 / span 1');
		expect(html).toContain('Inside');
		expect(html).toContain('Front Page');
		expect(html).toContain('More');
		// The band moves below the index, not on top of it.
		expect(html).toContain('grid-row: 8 / span 2');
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

	it('shrinks a wide body picture to fit its reserved box, without cropping its sides', () => {
		// A tweet screenshot: wider, in aspect, than the 14-row box the
		// composer reserved. Cropping it to the box cuts its text; the whole
		// picture must fit inside the reserved rows instead.
		const edition: Edition = {
			...SPLIT,
			items: [
				item({
					position: 0,
					title: 'A wide picture',
					body: [
						{ kind: 'paragraph', text: 'Lead-in.' },
						{ kind: 'image', url: 'https://example.com/tweet.png', alt: 'A wide tweet' },
						{ kind: 'paragraph', text: 'After.' }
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
						parts: 1,
						blockStart: 0,
						blockEnd: 2,
						continuesOnPage: null,
						continuedFromPage: null
					},
					display: {
						runs: [
							{ kind: 'text', from: 0, to: 0 },
							{ kind: 'figure', block: 1, rows: 14 },
							{ kind: 'text', from: 2, to: 2 }
						]
					}
				})
			]
		};
		const html = sheet('A1', edition);
		const figure = /<img[^>]*tweet\.png[^>]*>/g.exec(html)?.[0] ?? '';
		expect(figure).toContain('object-contain');
		expect(figure).not.toContain('object-cover');
	});
});

const GRID: PageBox = {
	columns: 12,
	gutter_px: 12,
	content_width_px: 674,
	content_height_px: 987,
	size_px: 17,
	row_px: 26,
	rows: 37
};

function blankPage(key: string): DrawnPage {
	return { key, sectionKey: 'front', items: [], mastheadRows: 0, sectionStart: true };
}

describe('the magazine cover', () => {
	const PAGE = { w: 794, h: 1123 };

	function cover(count: number) {
		const pages = Array.from({ length: count }, (_, index) => blankPage(`A${index + 1}`));
		return render(CoverPage, {
			props: { edition: DEMO, pages, pageSize: PAGE, grid: GRID, onOpen: () => {} }
		}).body;
	}

	it('prints one thumbnail per page', () => {
		expect((cover(5).match(/<button/g) ?? []).length).toBe(5);
	});

	it('keeps the grid still while the paper fits', () => {
		expect(cover(8)).not.toContain('data-cover-grid');
	});

	it('makes the grid scrollable when the paper cannot fit', () => {
		const html = cover(30);
		expect(html).toContain('data-cover-grid');
		expect((html.match(/<button/g) ?? []).length).toBe(30);
	});
});

describe('the In Brief rail', () => {
	it('opens with the block label the composer charged, in the rows above the rail', () => {
		// row 6 is the seventh CSS line: the label sits in the two rows the
		// composer reserved above the first brief, in the rail's own columns.
		const html = sheet('A1', CONTRACT_EDITION);
		expect(html).toContain('In Brief');
		expect(html).toMatch(
			/class="block-label[^"]*"[^>]*grid-row: 7 \/ span 2; grid-column: 9 \/ span 4/
		);
		// Only the first brief of the block carries the label.
		expect((html.match(/block-label/g) ?? []).length).toBe(1);
	});

	it("prints each brief's source on the row the composer charged beneath its body", () => {
		const html = sheet('A1', CONTRACT_EDITION);
		// Two briefs on A1, each with its charged source line. The lead's own attribution is a
		// line of the same shape now (`DK0343`: the item's source attributes every placement), and
		// it is marked `data-attribution` so this counts the briefs' rows and not the lead's.
		const sourceLines = html.match(
			/<p class="font-label mt-1[^"]*"(?![^>]*data-attribution)[^>]*>Blackbird Spyplane<\/p>/g
		);
		expect(sourceLines?.length).toBe(2);
	});
});

describe('the placed sheets', () => {
	it('sit on the desk by transform, so the glide stays on the compositor', () => {
		const pages = [blankPage('A1'), blankPage('A2')];
		const markup = render(SheetGallery, {
			props: {
				sheets: [
					{ key: 'A1', x: 0, y: 0, w: 794, h: 1123 },
					{ key: 'A2', x: 818, y: 0, w: 794, h: 1123 }
				],
				pages,
				pageIndex: (key: string) => pages.findIndex((page) => page.key === key),
				edition: DEMO,
				grid: GRID,
				focus: false,
				activeKeys: [],
				labelVisible: false,
				targetKey: null,
				onFollow: () => {},
				glide: true
			}
		}).body;
		expect(markup).toContain('transform: translate3d(818px, 0px, 0)');
		expect(markup).not.toContain('left: 818px');
	});
});

describe('reader chrome', () => {
	it('does not float quiet-section notices over a populated paper', () => {
		const edition = {
			...DEMO,
			quietSections: [{ key: 'latest', title: 'Latest', empty: 'Nothing else in this window.' }]
		};
		const markup = render(ReaderChrome, {
			props: {
				edgeHint: null, edgeSide: 'left', flash: null, help: '',
				data: { slug: 'demo', edition, previous: null, next: null, editions: [], hasMore: false }
			}
		}).body;
		const printStart = markup.indexOf('class="print-edition');
		expect(printStart).toBeGreaterThan(0);
		const screenChrome = markup.slice(0, printStart);
		expect(screenChrome).not.toContain('Quiet today');
		expect(screenChrome).not.toContain('Nothing else in this window.');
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
