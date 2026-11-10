/**
 * The stored placement is the page (docs/composer-design.md §5.1, §11).
 *
 * **Written before `page.ts` exists** (TDD, TASK-DK0021). These are the rules
 * the browser is not allowed to guess:
 *
 *  - a page is the string the composer wrote ("A1"), not a computed index;
 *  - a block's grid position is the stored row and column, 1-based in CSS;
 *  - the page box comes from the frozen geometry, so no page-size table is
 *    needed in TypeScript and no line count can drift;
 *  - a part prints only its own body-block range, and only the first part
 *    prints the title (ADR-0013 §11).
 */
import { describe, expect, it } from 'vitest';
import {
	PANEL_HEADER_ROWS,
	briefOf,
	columnPx,
	gridStyle,
	headlineOf,
	isCut,
	jumpLine,
	pageBox,
	pageContract,
	pageOrder,
	panelGroups,
	partBlocks,
	placedPages,
	printedBlocks,
	plateAndCuts,
	sectionLabels,
	quietNotes,
	showsTitle,
	textColumns,
	type DrawnPage
} from './page';
import type { BodyBlock, Edition, EditionItem, PageGeometry, Placement, TypeSpec } from './types';

const GEOMETRY: PageGeometry = {
	page: 'a4',
	columns: 12,
	gutterPx: 12,
	widthPx: 794,
	heightPx: 1123,
	contentWidthPx: 674,
	contentHeightPx: 987
};

const TYPE_SPEC: TypeSpec = { family: 'source-serif-4', weight: 400, sizePx: 17, leadingPx: 26, columnPx: 320 };

function placed(over: Partial<Placement> = {}, item: Partial<EditionItem> = {}): EditionItem {
	return {
		sectionKey: 'front',
		position: 0,
		type: 'article',
		title: 'A headline',
		url: null,
		publishedAt: null,
		source: 'alpha',
		reasons: [],
		placement: {
			page: 'A1',
			row: 6,
			col: 0,
			colSpan: 12,
			rowSpan: 6,
			lines: 6,
			blockKey: 'lead',
			role: 'main',
			part: 1,
			parts: 1,
			blockStart: 0,
			blockEnd: 1,
			continuesOnPage: null,
			continuedFromPage: null,
			...over
		},
		...item
	};
}

function paper(items: EditionItem[], over: Partial<Edition> = {}): Edition {
	return {
		paperName: 'The Daily Tea',
		number: 42,
		localDate: '2026-10-18',
		composedAt: '2026-10-18T06:00:00Z',
		timezone: 'UTC',
		status: 'ready',
		layout: { schema: 1, name: 'The Daily', sections: [] },
		items,
		pageCount: 2,
		geometry: GEOMETRY,
		typeSpec: TYPE_SPEC,
		...over
	};
}

const PARAGRAPHS: BodyBlock[] = [
	{ kind: 'paragraph', text: 'one' },
	{ kind: 'paragraph', text: 'two' },
	{ kind: 'paragraph', text: 'three' }
];

describe('the pages the composer froze', () => {
	it('groups items by the stored page, in reading order', () => {
		const pages = placedPages(
			paper([
				placed({ page: 'B1', row: 0 }, { sectionKey: 'more' }),
				placed({ page: 'A1', row: 18 }),
				placed({ page: 'A1', row: 6 })
			])
		);
		expect(pages.map((p) => p.key)).toEqual(['A1', 'B1']);
		expect(pages[0].items.map((i) => i.placement.row)).toEqual([6, 18]);
	});

	it('orders pages by letter, then number, not by insertion order', () => {
		const pages = placedPages(
			paper([
				placed({ page: 'B1' }),
				placed({ page: 'A10' }),
				placed({ page: 'A2' }),
				placed({ page: 'A1' })
			])
		);
		expect(pages.map((p) => p.key)).toEqual(['A1', 'A2', 'A10', 'B1']);
	});

	it('puts side-by-side blocks in column order', () => {
		const pages = placedPages(paper([placed({ row: 6, col: 8 }), placed({ row: 6, col: 0 })]));
		expect(pages[0].items.map((i) => i.placement.col)).toEqual([0, 8]);
	});

	it('returns nothing for an edition composed before schema 3', () => {
		// The reader still has the flow layout for these; that is the fallback.
		expect(placedPages(paper([{ ...placed(), placement: undefined }]))).toEqual([]);
	});

	it('names each section on the index line, with the letter it printed at', () => {
		// The letter comes from the page's own placement, so the index cannot
		// name a page the section is not on. Here Books starts on B1 because the
		// front section spent A1.
		const pages = placedPages(
			paper(
				[
					// Nine rows: the nameplate, the index line, and the section band.
					placed({ page: 'A1', row: 9 }),
					placed({ page: 'B1', row: 2 }, { sectionKey: 'books' })
				],
				{
					layout: {
						schema: 1,
						name: 'The Daily',
						sections: [
							{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
							{ key: 'books', title: 'Books', span: 12, style: 'story' }
						]
					}
				}
			)
		);
		expect(pages[0].inside).toEqual([
			{ title: 'Front Page', letter: 'A1' },
			{ title: 'Books', letter: 'B1' }
		]);
		expect(pages[0].insideRows).toBe(1);
		// This edition predates the frozen contract, so it keeps the band that
		// composer charged on the first page (see the contract cases below).
		expect(pages[0].sectionBandRows).toBe(2);
	});

	it('names the story the paper leads with, where the index line is drawn', () => {
		// What leads is the composer's decision, read back through `roleOf`:
		// the section is authored `lead`, so its opening item is the lead. The
		// index line names it in the row it already owns, and the section
		// entries after it are unchanged.
		const pages = placedPages(
			paper(
				[
					placed({ page: 'A1', row: 9 }, { title: 'The council votes tonight' }),
					placed({ page: 'B1', row: 2 }, { sectionKey: 'books' })
				],
				{
					layout: {
						schema: 1,
						name: 'The Daily',
						sections: [
							{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
							{ key: 'books', title: 'Books', span: 12, style: 'story' }
						]
					}
				}
			)
		);
		// A story that ends where it starts has one page to name.
		expect(pages[0].lead).toEqual({ from: 'A1', to: 'A1' });
		expect(pages[0].inside).toEqual([
			{ title: 'Front Page', letter: 'A1' },
			{ title: 'Books', letter: 'B1' }
		]);
		// Only page 1 carries it: the later pages lead with no story.
		expect(pages[1].lead).toBeUndefined();
	});

	it('keeps the extent on the lead when two stories share a block', () => {
		// A block is a place on the page, not a story: a second story can print
		// in the same block on a later page. The extent is the lead's own pages,
		// so it cannot run into a neighbour's (production-t5d, second defect).
		const pages = placedPages(
			paper(
				[
					placed({ page: 'A1', row: 9 }, { title: 'The lead', itemVersionId: 'v-lead' }),
					placed(
						{ page: 'A3', row: 0, part: 1 },
						{ title: 'A different story', position: 1, itemVersionId: 'v-other' }
					)
				],
				{
					layout: {
						schema: 1,
						name: 'The Daily',
						sections: [{ key: 'front', title: 'Front Page', span: 12, style: 'lead' }]
					}
				}
			)
		);
		expect(pages[0].lead).toEqual({ from: 'A1', to: 'A1' });
	});

	it('names the last page a lead runs to', () => {
		// A lead continues as the same block (ADR-0019), so the extent comes from
		// the placements and not from a line count. This is the fact page 1
		// cannot show: the reader sees A1 and no more.
		const pages = placedPages(
			paper(
				[
					placed({ page: 'A1', row: 9 }),
					placed({ page: 'A2', row: 0 }, { position: 1 }),
					placed({ page: 'A10', row: 0 }, { position: 2 }),
					placed({ page: 'B1', row: 2, blockKey: 'main' }, { sectionKey: 'books' })
				],
				{
					layout: {
						schema: 1,
						name: 'The Daily',
						sections: [
							{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
							{ key: 'books', title: 'Books', span: 12, style: 'story' }
						]
					}
				}
			)
		);
		expect(pages[0].lead).toEqual({ from: 'A1', to: 'A10' });
	});

	it('names no lead when the first page holds none', () => {
		// A paper of briefs, or an edition whose layout states no lead: the index
		// line prints exactly what it printed before, so the token cannot invent
		// a story the composer did not put forward.
		const [first] = placedPages(
			paper([placed({ page: 'A1', row: 6, colSpan: 4, blockKey: 'rail' })], {
				layout: {
					schema: 1,
					name: 'The Daily',
					sections: [{ key: 'front', title: 'Front Page', span: 12, style: 'list' }]
				}
			})
		);
		expect(first.lead).toBeUndefined();
	});

	it('names a section that begins mid-page, where it really begins', () => {
		// Two sections can share a sheet (ADR-0018). The second one starts below
		// the first, and the index still names the sheet it printed on.
		const pages = placedPages(
			paper(
				[
					placed({ page: 'A1', row: 9 }),
					placed({ page: 'A1', row: 20 }, { sectionKey: 'books' })
				],
				{
					layout: {
						schema: 1,
						name: 'The Daily',
						sections: [
							{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
							{ key: 'books', title: 'Books', span: 12, style: 'story' }
						]
					}
				}
			)
		);
		expect(pages[0].inside ?? []).toEqual([
			{ title: 'Front Page', letter: 'A1' },
			{ title: 'Books', letter: 'A1' }
		]);
	});

	it('prints no index for a paper with one section', () => {
		// An index of one entry is noise, and the paper would pay a row for it.
		const [first] = placedPages(paper([placed({ page: 'A1', row: 6 })]));
		expect(first.inside).toBeUndefined();
		expect(first.insideRows).toBeUndefined();
	});

	it('separates the first page section band from the masthead', () => {
		const [first] = placedPages(paper([placed({ row: 10 })], { composerVersion: '3' }));
		expect(first.mastheadRows).toBe(6);
		expect(first.sectionBandRows).toBe(4);
	});

	it('leaves the masthead band free above the first block of the first page', () => {
		const pages = placedPages(paper([placed({ page: 'A1', row: 6 })]));
		expect(pages[0].mastheadRows).toBe(6);
		// Only the page the paper starts on carries the nameplate.
		const more = placedPages(paper([placed({ page: 'B1', row: 0 })]));
		expect(more[0].mastheadRows).toBe(0);
	});

	it('reads A1 before A2 and B1', () => {
		expect(pageOrder('A1')).toBeLessThan(pageOrder('A2'));
		expect(pageOrder('A2')).toBeLessThan(pageOrder('B1'));
		expect(pageOrder('Z9')).toBeLessThan(pageOrder('AA1'));
		expect(pageOrder('nonsense')).toBe(Number.MAX_SAFE_INTEGER);
	});
});

describe('the page box', () => {
	it('comes from the frozen geometry, not a page-size table', () => {
		const box = pageBox(paper([placed()]));
		expect(box?.columns).toBe(12);
		expect(box?.content_width_px).toBe(674);
		expect(box?.row_px).toBe(26);
		// 987 px of content height at a 26 px leading holds 37 lines of type.
		expect(box?.rows).toBe(37);
	});

	it('divides into columns whose spans match the composer exactly', () => {
		const box = pageBox(paper([placed()]));
		expect(box).not.toBeNull();
		const width = box!.content_width_px;
		const gutter = box!.gutter_px;
		const col = columnPx(box!);
		for (let span = 1; span <= 12; span += 1) {
			// Python: span_px = (width + gutter) * span // columns - gutter.
			const composer = ((width + gutter) * span) / 12 - gutter;
			const css = span * col + (span - 1) * gutter;
			expect(css).toBeCloseTo(composer, 9);
		}
		// A full-width block is the whole content width, not one column short.
		expect(12 * col + 11 * gutter).toBeCloseTo(width, 9);
		expect(columnPx(box!)).toBeCloseTo((674 - 11 * 12) / 12, 9);
	});

	it('is null when there is no placement to draw', () => {
		expect(pageBox(paper([placed({ page: 'B1' })]))).not.toBeNull();
		expect(pageBox(paper([{ ...placed(), placement: undefined }]))).toBeNull();
	});
});

describe('grid placement', () => {
	it('is 1-based in CSS, so row 6 is line 7', () => {
		expect(gridStyle(placed({ row: 6, col: 0, colSpan: 12, rowSpan: 6 }).placement!)).toBe(
			'grid-row: 7 / span 6; grid-column: 1 / span 12'
		);
	});

	it('puts the second block of an 8+4 band beside the first', () => {
		expect(gridStyle(placed({ row: 6, col: 8, colSpan: 4, rowSpan: 6 }).placement!)).toBe(
			'grid-row: 7 / span 6; grid-column: 9 / span 4'
		);
	});
});

describe('the part a row prints', () => {
	it('keeps an image between paragraphs in its original position', () => {
		const body: BodyBlock[] = [PARAGRAPHS[0], { kind: 'image', url: 'https://example.test/x' }, PARAGRAPHS[1]];
		const item = placed({ blockStart: 1, blockEnd: 2 }, { body });
		expect(partBlocks(item)).toEqual(body.slice(1));
	});

	it('prints the stored block range, inclusive', () => {
		const item = placed({ blockStart: 1, blockEnd: 1 }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual([{ kind: 'paragraph', text: 'two' }]);
	});

	it('prints the whole body when the row names no range', () => {
		const item = placed({ blockStart: null, blockEnd: null }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual(PARAGRAPHS);
	});

	it('prints nothing rather than guessing when the range runs past the body', () => {
		const item = placed({ blockStart: 7, blockEnd: 9 }, { body: PARAGRAPHS });
		expect(partBlocks(item)).toEqual([]);
	});

	it('prints the title once, with the first part', () => {
		expect(showsTitle(placed({ part: 1 }))).toBe(true);
		expect(showsTitle(placed({ part: 2, parts: 2 }))).toBe(false);
		expect(showsTitle({ ...placed(), placement: undefined })).toBe(true);
	});
});

describe('the jump line', () => {
	it('says where the story continues, from the stored pointer', () => {
		expect(jumpLine(placed({ continuesOnPage: 'A3', part: 1, parts: 2 }))).toBe(
			'Continued on page A3'
		);
	});

	it('says where a continuation came from', () => {
		expect(jumpLine(placed({ continuedFromPage: 'A1', part: 2, parts: 2 }))).toBe(
			'Continued from page A1'
		);
	});

	it('says nothing when the story ends on this page', () => {
		expect(jumpLine(placed())).toBeNull();
	});
});

describe('the columnar page (ADR-0017)', () => {
	it('splits the reserved head rows into nameplate and section band on v4', () => {
		const pages = placedPages(
			paper([placed({ page: 'A1', row: 10, blockStart: 0 })], { composerVersion: '4' })
		);
		expect(pages[0].mastheadRows).toBe(6);
		expect(pages[0].sectionBandRows).toBe(4);
	});

	it('leaves a version-3 edition with its own head split', () => {
		const pages = placedPages(
			paper([placed({ page: 'A1', row: 10, blockStart: 0 })], { composerVersion: '3' })
		);
		expect(pages[0].mastheadRows).toBe(6);
		expect(pages[0].sectionBandRows).toBe(4);
	});

	it('sets a wide story in two columns and a narrow block in one', () => {
		expect(textColumns(12)).toBe(2);
		expect(textColumns(8)).toBe(2);
		expect(textColumns(4)).toBe(1);
	});

	it('lifts the first picture out as a plate and leaves the rest as cuts', () => {
		const blocks = [
			{ kind: 'paragraph' as const, text: 'before' },
			{ kind: 'image' as const, url: 'https://example.test/one.jpg' },
			{ kind: 'paragraph' as const, text: 'after' }
		];
		const { plate, rest } = plateAndCuts(blocks, 2);
		expect(plate?.url).toBe('https://example.test/one.jpg');
		expect(rest.map((block) => block.kind)).toEqual(['paragraph', 'paragraph']);

		const single = plateAndCuts(blocks, 1);
		expect(single.plate).toBeNull();
		expect(single.rest).toHaveLength(3);
	});

	it('groups a panel by block and reserves its header and footer', () => {
		const page: DrawnPage = {
			key: 'A2',
			sectionKey: 'front',
			sectionStart: false,
			mastheadRows: 0,
			items: [
				{
					item: placed({}, { type: 'video', title: 'One' }),
					placement: { ...(placed().placement as Placement), row: 10, col: 0, colSpan: 4, rowSpan: 5, role: 'tile' }
				},
				{
					item: placed({}, { type: 'video', title: 'Two', position: 2 }),
					placement: { ...(placed().placement as Placement), row: 10, col: 4, colSpan: 4, rowSpan: 5, role: 'tile' }
				}
			]
		};
		const [group] = panelGroups(page);
		expect(group.label).toBe('Watch');
		expect(group.items).toHaveLength(2);
		expect(group.headerRow).toBe(10 - PANEL_HEADER_ROWS);
		expect(group.footerRow).toBe(15);
	});
});

describe('section labels on a shared sheet', () => {
	const items = [
		placed({ row: 4, rowSpan: 20 }, { sectionKey: 'front', position: 0 }),
		placed({ row: 26, rowSpan: 6 }, { sectionKey: 'wire', position: 1 })
	];
	const layout = {
		schema: 3,
		name: 'Front page',
		sections: [
			{ key: 'front', title: 'Front Page', span: 12, style: 'lead' },
			{ key: 'wire', title: 'The Wire', span: 12, style: 'list' }
		]
	};

	it('labels the section that starts below another one', () => {
		const page = placedPages(paper(items))[0];
		expect(sectionLabels(page, layout)).toEqual([
			{ row: 24, col: 0, colSpan: 12, title: 'The Wire' }
		]);
	});

	it('labels nothing when a sheet holds one section', () => {
		const page = placedPages(paper([items[0]]))[0];
		expect(sectionLabels(page, layout)).toEqual([]);
	});
});

describe('quietNotes', () => {
	it('keeps only the notes charged to this page, in row order', () => {
		const edition = {
			notes: [
				{ key: 'books', title: 'Books', text: 'Nothing new today.', page: 'A1', row: 42 },
				{ key: 'local', title: 'Local', text: 'Quiet.', page: 'A2', row: 3 },
				{ key: 'sport', title: 'Sport', text: 'Quiet.', page: 'A1', row: 9 }
			]
		} as unknown as Edition;
		expect(quietNotes({ key: 'A1' } as DrawnPage, edition).map((note) => note.key)).toEqual([
			'sport',
			'books'
		]);
	});

	it('says nothing for an edition composed before notes existed', () => {
		expect(quietNotes({ key: 'A1' } as DrawnPage, {} as Edition)).toEqual([]);
	});
});

// --- The page contract, as the renderer reads it (docs/page-contract.md) ----

describe('the page contract', () => {
	const CONTRACT = {
		mastheadRows: 6,
		sectionBandRows: 2,
		sharedLabelRows: 2,
		panelHeaderRows: 2,
		panelFooterRows: 1,
		entryMax: 24,
		typePx: { lead: 38, story: 22, brief: 17, label: 13, micro: 10 },
		typeLadder: [38, 22, 17, 13, 10],
		textColumnsMinSpan: 7,
		plateAspect: [3, 2] as [number, number],
		brief: { headlineLines: 2, bodyLines: 6 }
	};

	it('gives the first page a nameplate and no band, as the composer charges it', () => {
		// The opening section's first page is the paper's, so the composer
		// charges no band there. A band drawn anyway printed two labels on one
		// row — the sheet's, and the block's own header.
		const pages = placedPages(
			paper([placed({ row: 8 })], {
				composerVersion: '5',
				geometry: { ...GEOMETRY, contract: CONTRACT }
			})
		);
		expect(pages[0].mastheadRows).toBe(6);
		expect(pages[0].sectionBandRows).toBe(0);
	});

	it('gives a section its band on the page it opens inside the paper', () => {
		const pages = placedPages(
			paper([placed({ page: 'A1', row: 8 }), placed({ page: 'B1', row: 2 }, { sectionKey: 'more' })], {
				composerVersion: '5',
				geometry: { ...GEOMETRY, contract: CONTRACT }
			})
		);
		expect(pages[1].mastheadRows).toBe(0);
		expect(pages[1].sectionBandRows).toBe(2);
	});

	it('keeps the four-row band of an edition composed before the contract', () => {
		const pages = placedPages(paper([placed({ row: 10 })], { composerVersion: '4' }));
		expect(pages[0].mastheadRows).toBe(6);
		expect(pages[0].sectionBandRows).toBe(4);
	});

	it('prints a brief from the text the composer charged, not the body', () => {
		const item = placed({}, {
			title: 'The long headline the composer clipped',
			body: [{ kind: 'paragraph', text: 'The full article, which a brief must not print.' }],
			display: {
				brief: {
					headline: 'The long headline the composer …',
					text: 'The first six lines of the brief …',
					headline_lines: 2,
					body_lines: 6,
					truncated: true
				}
			}
		});
		expect(headlineOf(item)).toBe('The long headline the composer …');
		expect(printedBlocks(item, item.body ?? [])).toEqual([
			{ kind: 'paragraph', text: 'The first six lines of the brief …' }
		]);
		expect(briefOf(item)?.body_lines).toBe(6);
	});

	it('draws the foot line only on a cut story, never on a brief', () => {
		const cut = placed({}, { display: { truncated: true } });
		expect(isCut(cut)).toBe(true);
		const brief = placed({}, {
			display: { truncated: true, brief: { headline: 'h', text: 't', headline_lines: 1, body_lines: 6, truncated: true } }
		});
		expect(isCut(brief)).toBe(false);
	});

	it('reads the department label rows from the edition', () => {
		const edition = paper([placed({ row: 0 })], {
			geometry: {
				...GEOMETRY,
				contract: { ...CONTRACT, sharedLabelRows: 3, panelHeaderRows: 4 }
			}
		});
		const labels = sectionLabels(
			{
				key: 'A1',
				sectionKey: 'front',
				items: [
					{ item: { ...placed({ row: 0 }), sectionKey: 'front' }, placement: { ...(placed({ row: 0 }).placement as Placement) } },
					{ item: { ...placed({ row: 10 }), sectionKey: 'more' }, placement: { ...(placed({ row: 10 }).placement as Placement), sectionKey: 'more' } }
				],
				mastheadRows: 0,
				sectionBandRows: 0,
				sectionStart: true
			},
			edition.layout,
			pageContract(edition)
		);
		// The label sits in the rows the composer reserved: the placement's row
		// minus the contract's label height (10 - 3).
		expect(labels[0]?.row).toBe(7);
	});
});
