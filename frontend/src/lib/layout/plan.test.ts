import { describe, expect, it } from 'vitest';
import {
	buildPagePlan,
	clampSpan,
	gridColumnsClass,
	normalizeStyle,
	packRows,
	PARTIAL_NOTICE,
	PAGE_COLUMNS,
	pageIdFor,
	assignColumns,
	sectionMeta,
	sheetLetter,
	spanClass,
	storySpans,
	summariseSources
} from './plan';
import { orderClass, textColumnClass } from './columns';
import { describeCuts } from './plan';
import { estimateSheetHeight } from './estimate';
import type { Edition, EditionItem, LayoutSection } from './types';

function section(key: string, span: number, extra: Partial<LayoutSection> = {}): LayoutSection {
	return { key, title: key.toUpperCase(), span, style: 'list', ...extra };
}

function item(sectionKey: string, position: number, source = 'A'): EditionItem {
	return {
		sectionKey,
		position,
		type: 'article',
		title: `${sectionKey} ${position}`,
		url: null,
		publishedAt: null,
		source,
		reasons: [{ kind: 'included', code: 'matched_feed', params: {} }]
	};
}

function edition(sections: LayoutSection[], items: EditionItem[], status: Edition['status'] = 'ready'): Edition {
	return {
		paperName: 'Test',
		number: 1,
		localDate: '2026-10-12',
		composedAt: '2026-10-12T10:00:00Z',
		timezone: 'UTC',
		status,
		layout: { schema: 1, name: 'x', sections },
		items
	};
}

describe('packRows', () => {
	const rowsOf = (spans: number[]) =>
		packRows(spans.map((span, index) => ({ span, id: index }))).map((row) =>
			row.map((s) => s.span)
		);

	it('puts 8 + 4 on one row', () => {
		expect(rowsOf([8, 4])).toEqual([[8, 4]]);
	});

	it('wraps 8 + 8 onto two rows', () => {
		expect(rowsOf([8, 8])).toEqual([[8], [8]]);
	});

	it('keeps order and never backfills an earlier row', () => {
		expect(rowsOf([8, 8, 4])).toEqual([[8], [8, 4]]);
		expect(rowsOf([6, 6, 12, 4, 4, 4])).toEqual([[6, 6], [12], [4, 4, 4]]);
	});

	it('clamps spans to 1..12', () => {
		expect(clampSpan(0)).toBe(1);
		expect(clampSpan(99)).toBe(12);
		expect(clampSpan(Number.NaN)).toBe(12);
		expect(rowsOf([20, 1])).toEqual([[20], [1]]);
	});
});

describe('normalizeStyle and spanClass', () => {
	it('falls back to list for an unknown style', () => {
		expect(normalizeStyle('lead')).toBe('lead');
		expect(normalizeStyle('carousel')).toBe('list');
	});

	it('maps every span to a literal class', () => {
		expect(spanClass(8)).toBe('min-[720px]:col-span-8');
		expect(spanClass(100)).toBe('min-[720px]:col-span-12');
	});
});

describe('buildPagePlan', () => {
	const layout = [
		section('lead', 8, { style: 'lead' }),
		section('side', 4),
		section('wide', 12),
		section('left', 6),
		section('right', 6)
	];

	it('lays out a full edition in layout order', () => {
		const plan = buildPagePlan(
			edition(layout, [
				item('lead', 0),
				item('side', 0),
				item('wide', 0),
				item('left', 0),
				item('right', 0)
			])
		);
		expect(plan.format).toBe('full');
		expect(plan.rows.map((row) => row.map((s) => s.key))).toEqual([
			['lead', 'side'],
			['wide'],
			['left', 'right']
		]);
		expect(plan.narrow).toBe(false);
		expect(plan.notice).toBeNull();
	});

	it('sorts items by position within a section', () => {
		const plan = buildPagePlan(
			edition([section('a', 12)], [item('a', 2), item('a', 0), item('a', 1)])
		);
		expect(plan.rows[0][0].items.map((i) => i.position)).toEqual([0, 1, 2]);
	});

	it('collapses an empty section without a message', () => {
		const plan = buildPagePlan(
			edition(layout, [item('lead', 0), item('side', 0), item('wide', 0), item('left', 0)])
		);
		const keys = plan.rows.flat().map((s) => s.key);
		expect(keys).not.toContain('right');
	});

	it('keeps an empty section that has its own message', () => {
		const withMessage = [section('a', 6), section('b', 6, { empty: 'Nothing today.' })];
		const plan = buildPagePlan(edition(withMessage, [item('a', 0)]));
		const b = plan.rows.flat().find((s) => s.key === 'b');
		expect(b?.message).toBe('Nothing today.');
		expect(b?.items).toEqual([]);
	});

	it('widens a row left holding one section after a collapse', () => {
		// `side` collapses, so the 8-wide lead would float in two thirds.
		const plan = buildPagePlan(
			edition(
				[section('lead', 8), section('side', 4), section('x', 12), section('y', 12)],
				[item('lead', 0), item('x', 0), item('y', 0)]
			)
		);
		expect(plan.rows[0].map((s) => [s.key, s.span])).toEqual([['lead', 12]]);
	});

	it('does not widen a designed 8-wide row when nothing collapsed', () => {
		const plan = buildPagePlan(
			edition([section('a', 8), section('b', 8)], [item('a', 0), item('b', 0)])
		);
		expect(plan.rows.map((row) => row.map((s) => s.span))).toEqual([[8], [8]]);
	});

	it('is quiet when there are no items', () => {
		const plan = buildPagePlan(edition(layout, []));
		expect(plan.format).toBe('quiet');
		expect(plan.rows).toEqual([]);
		expect(plan.itemCount).toBe(0);
	});

	it('uses one narrow column when sections collapse down to one or two', () => {
		const plan = buildPagePlan(edition(layout, [item('lead', 0), item('right', 0)]));
		expect(plan.format).toBe('limited');
		expect(plan.narrow).toBe(true);
		expect(plan.rows.map((row) => row.map((s) => [s.key, s.span, s.style]))).toEqual([
			[['lead', 12, 'lead']],
			[['right', 12, 'list']]
		]);
	});

	it('shows a plain notice for a partial edition', () => {
		const plan = buildPagePlan(
			edition(layout, layout.map((s) => item(s.key, 0)), 'partial')
		);
		expect(plan.format).toBe('limited');
		expect(plan.notice).toBe(PARTIAL_NOTICE);
	});

	it('counts distinct sources and items', () => {
		const plan = buildPagePlan(
			edition([section('a', 12)], [item('a', 0, 'X'), item('a', 1, 'X'), item('a', 2, 'Y')])
		);
		expect(plan.itemCount).toBe(3);
		expect(plan.sourceCount).toBe(2);
	});
});

describe('notices and sources', () => {
	it('keeps a section that has only an unavailable-source notice', () => {
		const layout = [section('a', 12), section('b', 12)];
		const withNotice: Edition = {
			...edition(layout, [item('a', 0)]),
			notices: [{ sectionKey: 'b', source: 'X/Twitter' }]
		};
		const plan = buildPagePlan(withNotice);
		const b = plan.rows.flat().find((s) => s.key === 'b');
		expect(b?.notices.map((n) => n.source)).toEqual(['X/Twitter']);
		expect(b?.message).toBeNull();
	});

	it('groups sources by platform, falling back to the source name', () => {
		const make = (source: string, platform?: string): EditionItem => ({
			...item('a', 0, source),
			platform
		});
		expect(
			summariseSources([
				make('The Long Margin', 'Substack'),
				make('Plain Words', 'Substack'),
				make('Plain Words', 'Substack'),
				make('Tokyo Fashion')
			])
		).toEqual([
			{ name: 'Substack', sources: 2, items: 3 },
			{ name: 'Tokyo Fashion', sources: 1, items: 1 }
		]);
	});

	it('chooses grid columns from the number of cells', () => {
		expect(gridColumnsClass(1)).toBe('');
		expect(gridColumnsClass(2)).toBe('@xl:grid-cols-2');
		expect(gridColumnsClass(3)).toBe('@xl:grid-cols-3');
		expect(gridColumnsClass(4)).toContain('@4xl:grid-cols-4');
	});
});

describe('invariants over many layouts', () => {
	// A small deterministic generator, so a failure is reproducible.
	function rng(seed: number) {
		let state = seed;
		return () => {
			state = (state * 1664525 + 1013904223) % 4294967296;
			return state / 4294967296;
		};
	}

	it('packRows never overfills a row, never reorders, never drops a section', () => {
		const next = rng(42);
		for (let run = 0; run < 300; run += 1) {
			const count = 1 + Math.floor(next() * 12);
			const sections = Array.from({ length: count }, (_, index) => ({
				id: index,
				span: 1 + Math.floor(next() * 14) // includes out-of-range spans
			}));
			const rows = packRows(sections);

			expect(rows.flat().map((s) => s.id)).toEqual(sections.map((s) => s.id));
			for (const row of rows) {
				const total = row.reduce((sum, s) => sum + clampSpan(s.span), 0);
				// A single oversized section is clamped to a full row; otherwise <= 12.
				expect(total).toBeLessThanOrEqual(12);
				expect(row.length).toBeGreaterThan(0);
			}
		}
	});

	it('buildPagePlan places each section at most once and keeps layout order', () => {
		const next = rng(7);
		for (let run = 0; run < 200; run += 1) {
			const count = 1 + Math.floor(next() * 8);
			const sections = Array.from({ length: count }, (_, index) =>
				section(`s${index}`, 1 + Math.floor(next() * 12))
			);
			const items = sections.flatMap((s) =>
				next() < 0.6 ? [item(s.key, 0), item(s.key, 1)] : []
			);
			const plan = buildPagePlan(edition(sections, items, next() < 0.2 ? 'partial' : 'ready'));

			const placed = plan.rows.flat().map((s) => s.key);
			expect(new Set(placed).size).toBe(placed.length);
			const order = sections.map((s) => s.key).filter((key) => placed.includes(key));
			expect(placed).toEqual(order);
			for (const row of plan.rows) {
				expect(row.reduce((sum, s) => sum + s.span, 0)).toBeLessThanOrEqual(12);
			}
			if (items.length === 0) expect(plan.format).toBe('quiet');
		}
	});

	it('every item lands in exactly one placed section', () => {
		const layout = [section('a', 6), section('b', 6), section('c', 12)];
		const items = [item('a', 0), item('a', 1), item('b', 0), item('c', 0), item('nowhere', 0)];
		const plan = buildPagePlan(edition(layout, items));
		const placedItems = plan.rows.flat().flatMap((s) => s.items);
		// An item whose section is not in the layout is not rendered.
		expect(placedItems).toHaveLength(4);
		expect(plan.itemCount).toBe(5);
	});
});

describe('sheets', () => {
	it('letters sheets A, B, C and wraps after Z', () => {
		expect([0, 1, 2, 25, 26].map(sheetLetter)).toEqual(['A', 'B', 'C', 'Z', 'A']);
	});

	it('summarises a section from its platforms and story count', () => {
		const make = (platform?: string): EditionItem => ({ ...item('a', 0), platform });
		expect(sectionMeta({ items: [make('Substack'), make('Substack'), make('RSS')] })).toBe(
			'From Substack, RSS · 3 stories'
		);
		expect(sectionMeta({ items: [make()] })).toBe('1 story');
		expect(sectionMeta({ items: [] })).toBe('');
	});
});

describe('the two-column page', () => {
	it('closes every row for any number of stories', () => {
		for (let count = 1; count <= 12; count += 1) {
			const spans = storySpans(count);
			expect(spans).toHaveLength(count);
			let used = 0;
			for (const span of spans) {
				used += span;
				expect(used).toBeLessThanOrEqual(PAGE_COLUMNS);
				if (used === PAGE_COLUMNS) used = 0;
			}
			expect(used).toBe(0);
		}
	});

	it('is only ever two columns wide', () => {
		expect(PAGE_COLUMNS).toBe(2);
		expect(textColumnClass(1)).toBe('');
		expect(textColumnClass(2)).toBe('min-[900px]:columns-2');
		// Anything wider is clamped: text is never split into narrow strips.
		expect(textColumnClass(6)).toBe('min-[900px]:columns-2');
	});

	it('opens an odd count with a feature across the page', () => {
		expect(storySpans(0)).toEqual([]);
		expect(storySpans(1)).toEqual([2]);
		expect(storySpans(2)).toEqual([1, 1]);
		expect(storySpans(3)).toEqual([2, 1, 1]);
		expect(storySpans(4)).toEqual([1, 1, 1, 1]);
	});
});

describe('placing pages in two columns', () => {
	it('puts each page under the shorter column', () => {
		// A1 is tall; B1, C1 and D1 stack beside it until the left catches up.
		expect(assignColumns([1700, 550, 600, 520, 1700, 640])).toEqual([0, 1, 1, 1, 1, 0]);
	});

	it('starts left on a tie and alternates for equal pages', () => {
		expect(assignColumns([500, 500, 500, 500])).toEqual([0, 1, 0, 1]);
		expect(assignColumns([])).toEqual([]);
		expect(assignColumns([900])).toEqual([0]);
	});

	it('never leaves one column more than one page taller than the other', () => {
		const heights = [1200, 400, 900, 300, 1500, 250, 700, 800];
		const columns = assignColumns(heights);
		const used = [0, 0];
		heights.forEach((h, i) => (used[columns[i]] += h));
		// The greedy rule keeps the gap below the tallest single page.
		expect(Math.abs(used[0] - used[1])).toBeLessThan(Math.max(...heights));
	});

	it('keeps each column in page order', () => {
		const columns = assignColumns([300, 900, 200, 700, 400, 500]);
		for (const column of [0, 1]) {
			const indexes = columns.flatMap((c, i) => (c === column ? [i] : []));
			expect(indexes).toEqual([...indexes].sort((a, b) => a - b));
		}
	});

	it('gives pages ids without spaces', () => {
		expect(pageIdFor('A1')).toBe('page-A1');
		expect(pageIdFor('Back page')).toBe('page-Back-page');
	});

	it('orders pages for the single-column layout', () => {
		expect(orderClass(0)).toBe('order-1');
		expect(orderClass(5)).toBe('order-6');
		expect(orderClass(99)).toBe('order-last');
	});
});

describe('estimating a sheet before it is measured', () => {
	const story = (chars: number, extra: Partial<EditionItem> = {}): EditionItem => ({
		...item('a', 0),
		title: 'A headline of some length',
		body: [{ kind: 'paragraph', text: 'x'.repeat(chars) }],
		...extra
	});
	const placed = (items: EditionItem[], style: 'grid' | 'lead' = 'grid') => ({
		key: 'a',
		title: 'A',
		style,
		span: 12,
		items,
		notices: [],
		message: null
	});

	it('is taller for more text', () => {
		const short = estimateSheetHeight(placed([story(300), story(300)]), false);
		const long = estimateSheetHeight(placed([story(3000), story(3000)]), false);
		expect(long).toBeGreaterThan(short);
	});

	it('is taller with a photograph', () => {
		const plain = estimateSheetHeight(placed([story(600)]), false);
		const photo = estimateSheetHeight(
			placed([story(600, { image: { alt: 'Photo', caption: 'A caption' } })]),
			false
		);
		expect(photo).toBeGreaterThan(plain);
	});

	it('counts the masthead on the first sheet', () => {
		const items = [story(600)];
		expect(estimateSheetHeight(placed(items), true)).toBeGreaterThan(
			estimateSheetHeight(placed(items), false)
		);
	});

	it('gives a lead story its banner and photograph', () => {
		const lead = story(1500, { image: { alt: 'Photo' }, summary: 'A deck' });
		expect(estimateSheetHeight(placed([lead], 'lead'), true)).toBeGreaterThan(
			estimateSheetHeight(placed([story(1500)]), true)
		);
	});

	it('has a fixed height for the back page', () => {
		expect(estimateSheetHeight(null, false)).toBeGreaterThan(0);
	});
});

describe('estimating a sheet with typed blocks', () => {
	const base = (body: EditionItem['body']): EditionItem => ({
		...item('a', 0),
		title: 'A headline',
		body
	});
	const sheet = (entry: EditionItem) =>
		estimateSheetHeight(
			{ key: 'a', title: 'A', style: 'grid', span: 12, items: [entry], notices: [], message: null },
			false
		);

	it('counts list items as text and ignores image blocks', () => {
		const prose = sheet(base([{ kind: 'paragraph', text: 'word '.repeat(200) }]));
		const list = sheet(base([{ kind: 'list', ordered: false, items: Array(40).fill('an item of text') }]));
		const image = sheet(base([{ kind: 'image', url: 'https://example.com/a.jpg' }]));
		expect(list).toBeGreaterThan(sheet(base([{ kind: 'paragraph', text: 'short' }])));
		expect(prose).toBeGreaterThan(image);
	});
});

describe('describeCuts', () => {
	it('says nothing when nothing was cut', () => {
		expect(describeCuts(3, undefined)).toBe(null);
		expect(describeCuts(3, { window: 0, seen: 0, total: 0 })).toBe(null);
	});

	it('counts the pool as what printed plus what was cut', () => {
		const line = describeCuts(2, { window: 110, seen: 5, total: 117 }) ?? '';
		expect(line).toContain('printed 2 of 119');
		expect(line).toContain('110 fell outside the window');
		expect(line).toContain('5 were already in an earlier edition');
	});

	it('uses the singular for one cut item', () => {
		const line = describeCuts(9, { window: 0, seen: 1, total: 2 }) ?? '';
		expect(line).toContain('1 was already in an earlier edition');
		expect(line).toContain('1 lost to a cap or a duplicate');
	});
});
