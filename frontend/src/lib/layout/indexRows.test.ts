/**
 * The plan states the index line's rows, and the reader draws inside them (TASK-DK0351).
 *
 * `d77b9979` put the arithmetic on the plan (`index.rows`, from
 * `backend/app/composition/inside_line.py`) and the sheet reads `edition.planIndexRows`. Until
 * the API carried the field that read was dead code: every edition took the fallback, so the
 * composer's number and the sheet's number were two authors of one row span.
 *
 * This file proves **both directions**, because one direction is not a demotion:
 *
 *  - the field wins when it arrives, even where it disagrees with the sheet's own arithmetic;
 *  - the fallback still answers when it does not, which is the edition composed before the
 *    plan stated the count (and the one whose plan states no index sheet at all).
 */
import { describe, expect, it } from 'vitest';
import { toEdition } from './adapt';
import type { components } from '../api/generated/client';

type EditionDetailResponse = components['schemas']['EditionDetailResponse'];
import { indexLineRows, placedPages } from './page';
import type { Edition, EditionItem, PageGeometry, Placement, TypeSpec } from './types';

const GEOMETRY: PageGeometry = {
	page: 'a4',
	columns: 12,
	gutterPx: 12,
	widthPx: 794,
	heightPx: 1123,
	contentWidthPx: 674,
	contentHeightPx: 987
};

const TYPE_SPEC: TypeSpec = {
	family: 'source-serif-4',
	weight: 400,
	sizePx: 17,
	leadingPx: 26,
	columnPx: 320
};

function placed(page: string, sectionKey: string, row: number): EditionItem {
	const placement: Placement = {
		page,
		row,
		col: 0,
		colSpan: 12,
		rowSpan: 6,
		lines: 6,
		blockKey: sectionKey,
		role: 'main',
		part: 1,
		parts: 1,
		blockStart: 0,
		blockEnd: 1,
		continuesOnPage: null,
		continuedFromPage: null
	};
	return {
		sectionKey,
		position: 0,
		type: 'article',
		title: `The ${sectionKey} story`,
		url: null,
		publishedAt: null,
		source: 'alpha',
		reasons: [],
		placement
	};
}

/** A paper of three sections: A1 starts the front, B1 art, B2 more. */
function paper(over: Partial<Edition> = {}): Edition {
	return {
		paperName: 'The Daily Tea',
		number: 42,
		localDate: '2026-11-11',
		composedAt: '2026-11-11T06:00:00Z',
		timezone: 'UTC',
		status: 'ready',
		layout: {
			schema: 3,
			name: 'The Daily',
			sections: [
				{ key: 'front', title: 'Front', span: 12, style: 'lead' },
				{ key: 'art', title: 'Art', span: 12, style: 'list' },
				{ key: 'more', title: 'More', span: 12, style: 'list' }
			]
		},
		// Row 7 leaves the six nameplate rows and one row for the line, so the line draws.
		items: [placed('A1', 'front', 7), placed('B1', 'art', 6), placed('B2', 'more', 6)],
		pageCount: 3,
		geometry: GEOMETRY,
		typeSpec: TYPE_SPEC,
		...over
	};
}

function insideRows(edition: Edition): number | undefined {
	return placedPages(edition)[0].insideRows;
}

/** What the sheet's own arithmetic asks for this paper, with no plan count to draw inside. */
function computed(edition: Edition): number {
	const entries = placedPages(edition)[0].inside ?? [];
	const micro = 10;
	const rowPx = edition.typeSpec?.leadingPx ?? GEOMETRY.contentHeightPx;
	return indexLineRows(entries, GEOMETRY.contentWidthPx, micro, rowPx);
}

describe('the index line draws inside the rows the plan reserved', () => {
	it('takes the plan’s count when the edition carries one', () => {
		const stated = insideRows(paper({ planIndexRows: 3 }));
		expect(stated).toBe(3);
	});

	it('and the count it takes is not the one its own arithmetic would have asked for', () => {
		// The two numbers must differ, or "the field wins" is not observable.
		const without = paper();
		const stated = insideRows({ ...without, planIndexRows: 3 });
		expect(stated).toBe(3);
		expect(computed(without)).toBeLessThan(3);
	});

	it('counts the rows itself when the edition states none, which is the older edition', () => {
		const edition = paper();
		expect(insideRows(edition)).toBe(computed(edition));
		expect(insideRows(edition)).toBeGreaterThan(0);
	});

	it('does not overrule the plan when it states 0: one author means the sheet draws none', () => {
		// `inside_line.inside_line_rows` states 0 only for a paper with at most one entry, so a
		// plan that states 0 above one entry is the plan's own error. The sheet does not correct it
		// with its arithmetic: that correction is the second author this field exists to remove.
		expect(insideRows(paper({ planIndexRows: 0 }))).toBeUndefined();
	});

	it('draws no line on a paper with one section, whatever the plan states', () => {
		const single = paper({
			planIndexRows: 3,
			layout: {
				schema: 3,
				name: 'The Daily',
				sections: [{ key: 'front', title: 'Front', span: 12, style: 'lead' }]
			},
			items: [placed('A1', 'front', 7)]
		});
		expect(insideRows(single)).toBeUndefined();
	});
});

describe('the API body reaches the sheet', () => {
	const detail = (extra: Record<string, unknown>): EditionDetailResponse =>
		({
			id: 'edition-1',
			paper_id: 'profile-1',
			number: 42,
			local_date: '2026-11-11',
			composed_at: '2026-11-11T06:00:00Z',
			status: 'ready',
			frozen_layout: { schema: 3, name: 'The Daily', sections: [] },
			frozen_sources: {},
			cut_window_count: 0,
			cut_seen_count: 0,
			owed_pictures: 0,
			paper_generation: 0,
			items: [],
			page_count: 3,
			...extra
		}) as EditionDetailResponse;

	it('carries the count the plan stated', () => {
		expect(toEdition(detail({ plan_index_rows: 3 })).planIndexRows).toBe(3);
	});

	it('and carries nothing when the plan stated none', () => {
		expect(toEdition(detail({ plan_index_rows: null })).planIndexRows).toBeUndefined();
		expect(toEdition(detail({})).planIndexRows).toBeUndefined();
	});
});
