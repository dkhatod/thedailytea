import { describe, expect, it } from 'vitest';
import type { components } from '../api/generated/client';

type EditionDetailResponse = components['schemas']['EditionDetailResponse'];
type EditionSummary = components['schemas']['EditionSummary'];
import {
	blocksFrom,
	imageFrom,
	layoutFrom,
	localDateOf,
	neighbours,
	sourceNameFor,
	toEdition,
	facetsFrom
} from './adapt';

const DETAIL: EditionDetailResponse = {
	id: '0b3a',
	paper_id: '0b3a-profile',
	number: 7,
	local_date: '2026-10-13',
	composed_at: '2026-10-13T10:02:00+00:00',
	status: 'ready',
	frozen_layout: {
		schema: 1,
		name: 'Front page',
		sections: [
			{ key: 'lead', title: 'Front Page', span: 8, style: 'lead' },
			{ key: 'side', title: 'Also today', span: 4, style: 'list', empty: 'Nothing else.' }
		]
	},
	frozen_sources: { 'long-margin': { name: 'The Long Margin', priority: 3, fresh: true } },
	cut_window_count: 3,
	cut_seen_count: 1,
	owed_pictures: 0,
	paper_generation: 0,
	items: [
		{
			section_key: 'lead',
			position: 1,
			title: 'Second',
			url: 'https://example.com/2',
			open_at: 'reader',
			reasons: [{ kind: 'included', code: 'matched_feed', params: { alias: 'long-margin' } }]
		},
		{
			section_key: 'lead',
			position: 0,
			title: null,
			url: null,
			open_at: 'reader',
			reasons: [{ kind: 'included', code: 'rank_newest', params: {} }]
		}
	]
};

describe('toEdition', () => {
	it('carries the source destination to the common reader action', () => {
		const detail = { ...DETAIL, items: [{ ...DETAIL.items[0], open_at: 'source' as const }] };
		expect(toEdition(detail).items[0].openAt).toBe('source');
	});

	it('preserves the stored composer version for historical placement semantics', () => {
		expect(toEdition({ ...DETAIL, composer_version: '3' }).composerVersion).toBe('3');
		expect(toEdition(DETAIL).composerVersion).toBeUndefined();
	});

	it('maps the detail response onto the page model', () => {
		const edition = toEdition(DETAIL);
		expect(edition.number).toBe(7);
		expect(edition.status).toBe('ready');
		expect(edition.localDate).toBe('2026-10-13');
		// The product default (backend app.core.papers.DEFAULT_PAPER_NAME), not the toolbar wordmark.
		expect(edition.paperName).toBe('My paper');
		expect(edition.layout.sections.map((s) => s.key)).toEqual(['lead', 'side']);
		expect(edition.items).toHaveLength(2);
	});

	it('reads the frozen frame selection declaration from frozen_layout', () => {
		const detail = {
			...DETAIL,
			frozen_layout: {
				...DETAIL.frozen_layout,
				frames: [
					{ frame_id: 'a4', width_px: 794, height_px: 1123, min_width_px: 700 },
					{ frame_id: 'phone', width_px: 390, height_px: 844, min_width_px: 0 }
				]
			}
		};
		expect(toEdition(detail).frames).toEqual([
			{ frameId: 'a4', minWidthPx: 700 },
			{ frameId: 'phone', minWidthPx: 0 }
		]);
	});

	it('leaves an invalid frame declaration unavailable', () => {
		const detail = {
			...DETAIL,
			frozen_layout: {
				...DETAIL.frozen_layout,
				frames: [
					{ frame_id: 'a4', min_width_px: 700 },
					{ frame_id: 'phone', min_width_px: 700 }
				]
			}
		};
		expect(toEdition(detail).frames).toBeUndefined();
	});

	it('names the source from the matched_feed alias', () => {
		const edition = toEdition(DETAIL);
		expect(edition.items[0].source).toBe('The Long Margin');
	});

	it('falls back to an empty source and the article renderer', () => {
		const second = toEdition(DETAIL).items[1];
		expect(second.source).toBe('');
		expect(second.type).toBe('article');
		expect(second.title).toBeNull();
	});

	it('treats an unknown status as ready and honours partial', () => {
		expect(toEdition({ ...DETAIL, status: 'weird' }).status).toBe('ready');
		expect(toEdition({ ...DETAIL, status: 'partial' }).status).toBe('partial');
	});

	it('uses the owner timezone for the local date and the options for the name', () => {
		const edition = toEdition(
			{ ...DETAIL, composed_at: '2026-10-13T02:30:00+00:00' },
			{ timezone: 'America/New_York', paperName: "cam's Daily Tea" }
		);
		expect(edition.localDate).toBe('2026-10-12');
		expect(edition.paperName).toBe("cam's Daily Tea");
	});
});

describe('sourceNameFor', () => {
	it('returns the alias when the source snapshot has no name', () => {
		const reasons = [{ kind: 'included', code: 'matched_feed', params: { alias: 'x' } }];
		expect(sourceNameFor(reasons, {})).toBe('x');
	});

	it('returns an empty string when no source matched', () => {
		expect(sourceNameFor([], { x: { name: 'X' } })).toBe('');
	});
});

describe('layoutFrom', () => {
	it('drops malformed sections and fills defaults', () => {
		const layout = layoutFrom({
			sections: [
				{ key: 'a', title: 'A', span: 4, style: 'grid' },
				{ title: 'no key' },
				'nonsense',
				{ key: 'b' }
			]
		});
		expect(layout.sections).toEqual([
			{ key: 'a', title: 'A', span: 4, style: 'grid', empty: undefined },
			{ key: 'b', title: 'b', span: 12, style: 'list', empty: undefined }
		]);
	});

	it('survives a layout with no sections', () => {
		expect(layoutFrom({}).sections).toEqual([]);
	});
});

describe('neighbours and local dates', () => {
	const summary = (number: number, composed: string): EditionSummary => ({
		id: String(number),
		number,
		local_date: composed.slice(0, 10),
		composed_at: composed,
		status: 'ready',
		item_count: 0,
		cut_window_count: 0,
		cut_seen_count: 0,
		cut_count: 0
	});
	const list = [
		summary(9, '2026-10-13T10:00:00Z'),
		summary(8, '2026-10-12T10:00:00Z'),
		summary(5, '2026-10-09T10:00:00Z')
	];

	it('finds the nearest older and newer edition', () => {
		expect(neighbours(list, 8)).toEqual({
			previous: { number: 5, localDate: '2026-10-09' },
			next: { number: 9, localDate: '2026-10-13' }
		});
	});

	it('has no newer edition for the latest and no older for the first', () => {
		expect(neighbours(list, 9).next).toBeNull();
		expect(neighbours(list, 5).previous).toBeNull();
	});

	it('computes the local date in a timezone', () => {
		expect(localDateOf('2026-10-13T02:30:00Z', 'America/New_York')).toBe('2026-10-12');
		expect(localDateOf('2026-10-13T02:30:00Z', 'UTC')).toBe('2026-10-13');
	});
});

describe('the reading fields (ADR-0010)', () => {
	const entry = (extra: Record<string, unknown>) =>
		toEdition({
			...DETAIL,
			items: [{ ...DETAIL.items[0], ...extra }]
		} as unknown as EditionDetailResponse).items[0];

	it('takes type, date, source, summary, author and image from the API', () => {
		const story = entry({
			type: 'video',
			published_at: '2026-10-12T09:40:00Z',
			source: 'Named by the API',
			summary: 'A short deck.',
			author: 'Ana Ruiz',
			image: { url: 'https://example.com/a.jpg', alt: 'A photo' }
		});
		expect(story.type).toBe('video');
		expect(story.publishedAt).toBe('2026-10-12T09:40:00Z');
		expect(story.source).toBe('Named by the API');
		expect(story.summary).toBe('A short deck.');
		expect(story.byline).toBe('Ana Ruiz');
		expect(story.image).toEqual({ url: 'https://example.com/a.jpg', alt: 'A photo' });
	});

	it('falls back to the snapshot for the source and to article for the type', () => {
		const story = entry({ type: null, source: null });
		expect(story.type).toBe('article');
		expect(story.source).toBe('The Long Margin');
	});

	it('uses the headline as alt text when the image has none', () => {
		expect(imageFrom({ url: 'https://example.com/a.jpg' }, 'The headline')?.alt).toBe('The headline');
		expect(imageFrom({ alt: 'no url' }, 'x')).toBeUndefined();
		expect(imageFrom(null, 'x')).toBeUndefined();
	});
});

describe('the composer display (TASK-DK0093)', () => {
	const displayOf = (display: Record<string, unknown>) =>
		toEdition({
			...DETAIL,
			items: [{ ...DETAIL.items[0], display }]
		} as unknown as EditionDetailResponse).items[0].display;

	it('carries the block label, the compact brief flag and presented_as', () => {
		const display = displayOf({
			label: 'The long read',
			brief: {
				headline: 'A headline',
				text: 'A brief line.',
				headline_lines: 2,
				body_lines: 3,
				truncated: true,
				compact: true,
				source: 'The Long Margin'
			},
			presented_as: {
				look: 'column',
				width: 'auto',
				span: 4,
				look_adjusted_from: 'lead',
				look_because: 'fit',
				width_because: 'space'
			}
		});
		expect(display).toEqual({
			label: 'The long read',
			brief: {
				headline: 'A headline',
				text: 'A brief line.',
				headline_lines: 2,
				body_lines: 3,
				truncated: true,
				compact: true,
				source: 'The Long Margin'
			},
			presented_as: {
				look: 'column',
				width: 'auto',
				span: 4,
				look_adjusted_from: 'lead',
				look_because: 'fit',
				width_because: 'space'
			}
		});
	});

	it('leaves label, compact and presented_as off when the display does not state them', () => {
		const display = displayOf({
			brief: { headline: 'A headline', text: 'A brief line.', headline_lines: 1, body_lines: 2, truncated: false },
			presented_as: {}
		});
		expect(display).toEqual({
			brief: { headline: 'A headline', text: 'A brief line.', headline_lines: 1, body_lines: 2, truncated: false }
		});
	});
});

describe('blocksFrom', () => {
	it('keeps the six kinds and drops anything else', () => {
		expect(
			blocksFrom([
				{ kind: 'paragraph', text: 'Para' },
				{ kind: 'heading', level: 3, text: 'Head' },
				{ kind: 'image', url: 'https://example.com/a.jpg', alt: 'Alt' },
				{ kind: 'list', ordered: true, items: ['a', 'b'] },
				{ kind: 'quote', text: 'Quote' },
				{ kind: 'code', text: 'x = 1' },
				{ kind: 'video', url: 'https://example.com/v' },
				'nonsense',
				{ kind: 'paragraph' },
				{ kind: 'paragraph', text: '   ' }
			])
		).toEqual([
			{ kind: 'paragraph', text: 'Para' },
			{ kind: 'heading', level: 3, text: 'Head' },
			{ kind: 'image', url: 'https://example.com/a.jpg', alt: 'Alt' },
			{ kind: 'list', ordered: true, items: ['a', 'b'] },
			{ kind: 'quote', text: 'Quote' },
			{ kind: 'code', text: 'x = 1' }
		]);
	});

	it('clamps heading levels and defaults a missing one', () => {
		expect(blocksFrom([{ kind: 'heading', level: 99, text: 'a' }])).toEqual([
			{ kind: 'heading', level: 6, text: 'a' }
		]);
		expect(blocksFrom([{ kind: 'heading', text: 'a' }])).toEqual([
			{ kind: 'heading', level: 2, text: 'a' }
		]);
	});

	it('drops empty lists and image blocks without a url', () => {
		expect(blocksFrom([{ kind: 'list', items: [] }, { kind: 'image' }])).toBeUndefined();
	});

	it('returns nothing for a missing or malformed body', () => {
		expect(blocksFrom(undefined)).toBeUndefined();
		expect(blocksFrom('text')).toBeUndefined();
		expect(blocksFrom([])).toBeUndefined();
	});
});

describe('the frozen page reaches the reader', () => {
	const detail = {
		id: 'e1',
		paper_id: 'p1',
		number: 42,
		composed_at: '2026-10-18T06:00:00Z',
		status: 'ready',
		frozen_layout: { schema: 3, name: 'The Daily', sections: [] },
		frozen_sources: {},
		cut_window_count: 0,
		cut_seen_count: 0,
		page_count: 2,
		geometry: {
			page: 'a4',
			columns: 12,
			gutter_px: 12,
			width_px: 794,
			height_px: 1123,
			content_width_px: 674,
			content_height_px: 987
		},
		type_spec: { family: 'source-serif-4', weight: 400, size_px: 17, leading_px: 26, column_px: 320 },
		items: [
			{
				section_key: 'front',
				position: 0,
				title: 'A lead',
				url: null,
				reasons: [],
				item_version_id: 'v1',
				page: 'A1',
				row: 6,
				col: 0,
				col_span: 12,
				row_span: 20,
				lines: 20,
				block_key: 'lead',
				role: 'main',
				part: 1,
				parts: 2,
				block_start: 0,
				block_end: 1,
				continues_on_page: 'A2',
				continued_from_page: null
			}
		]
	} as unknown as Parameters<typeof toEdition>[0];

	it('maps a quiet section so the page can say it was quiet', () => {
		const edition = toEdition({
			...detail,
			quiet_sections: [
				{ section_key: 'local', title: 'Local', empty: 'Nothing local today.' }
			]
		});
		expect(edition.quietSections).toEqual([
			{ key: 'local', title: 'Local', empty: 'Nothing local today.' }
		]);
	});

	it('reads the quiet sections\' printed lines, with the row they were charged', () => {
		// why: the composer charges one row for a quiet section and stores where · docs/composition-engine.md
		const edition = toEdition({
			...detail,
			notes: [
				{ section_key: 'books', title: 'Books', text: 'Nothing new today.', page: 'A2', row: 41 }
			]
		});
		expect(edition.notes).toEqual([
			{ key: 'books', title: 'Books', text: 'Nothing new today.', page: 'A2', row: 41 }
		]);
	});

	it('leaves notes off when the API reports none', () => {
		expect(toEdition(detail).notes).toBeUndefined();
	});

	it('leaves quietSections off when the API reports none', () => {
		expect(toEdition(detail).quietSections).toBeUndefined();
	});

	it('maps the placement so a page can be drawn, not guessed', () => {
		const edition = toEdition(detail);
		expect(edition.items[0].placement).toEqual({
			page: 'A1',
			row: 6,
			col: 0,
			colSpan: 12,
			rowSpan: 20,
			lines: 20,
			sectionKey: 'front',
			blockKey: 'lead',
			role: 'main',
			part: 1,
			parts: 2,
			blockStart: 0,
			blockEnd: 1,
			continuesOnPage: 'A2',
			continuedFromPage: null
		});
	});

	it('maps the version id a margin mark anchors to', () => {
		expect(toEdition(detail).items[0].itemVersionId).toBe('v1');
	});

	it('maps the page count, the box and the type spec', () => {
		const edition = toEdition(detail);
		expect(edition.pageCount).toBe(2);
		expect(edition.geometry?.contentWidthPx).toBe(674);
		expect(edition.typeSpec?.leadingPx).toBe(26);
	});

	it('treats a row with no page as unplaced rather than drawing it at page ""', () => {
		const unplaced = {
			...detail,
			items: [{ ...detail.items[0], page: null }]
		} as unknown as Parameters<typeof toEdition>[0];
		expect(toEdition(unplaced).items[0].placement).toBeUndefined();
	});

	it('leaves an older API without a grid on the flow layout', () => {
		const old = {
			...detail,
			page_count: null,
			geometry: null,
			type_spec: null,
			items: [{ section_key: 'front', position: 0, title: 'A lead', url: null, reasons: [] }]
		} as unknown as Parameters<typeof toEdition>[0];
		const edition = toEdition(old);
		expect(edition.geometry).toBeUndefined();
		expect(edition.pageCount).toBeUndefined();
		expect(edition.items[0].placement).toBeUndefined();
	});
});

describe('facetsFrom', () => {
	it('maps the API view to the page shape', () => {
		expect(
			facetsFrom({
				title: 'Autumn lecture',
				place: 'The Old Hall',
				when: '2026-11-14T19:30:00+00:00',
				when_kind: 'starts',
				duration_s: 90,
				art: { url: 'https://img.test/a.png', aspect: [4, 3] }
			})
		).toEqual({
			title: 'Autumn lecture',
			subtitle: undefined,
			art: { url: 'https://img.test/a.png', aspect: [4, 3] },
			when: '2026-11-14T19:30:00+00:00',
			whenKind: 'starts',
			durationS: 90,
			place: 'The Old Hall',
			badge: undefined,
			summary: undefined
		});
	});

	it('stands a bad aspect and an unknown time kind back to the default', () => {
		const facets = facetsFrom({
			title: 'x',
			when_kind: 'sometime',
			art: { url: 'https://img.test/a.png', aspect: ['wide', 9] }
		});
		expect(facets?.whenKind).toBe('published');
		expect(facets?.art?.aspect).toEqual([16, 9]);
	});

	it('is undefined when the API sends none', () => {
		expect(facetsFrom(null)).toBeUndefined();
		expect(facetsFrom({ art: { url: '' } })?.art).toBeUndefined();
	});
});
