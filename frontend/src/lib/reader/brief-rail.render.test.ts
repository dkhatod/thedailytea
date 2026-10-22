import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { DEMO } from '../server/fixtures';
import { pageBox, placedPages } from '../layout/page';
import type { Edition } from '../layout/types';
import PlacedSheet from './PlacedSheet.svelte';

function draw(compact: boolean): string {
	const brief = {
		headline: 'The morning report', text: 'A compact italic brief.',
		headline_lines: 1, body_lines: 1, truncated: false, source: 'Local desk',
		...(compact ? { compact: true } : {})
	};
	const edition: Edition = {
		...DEMO,
		composerVersion: '6',
		geometry: {
			page: 'a4', columns: 12, gutterPx: 12, widthPx: 794, heightPx: 1123,
			contentWidthPx: 674, contentHeightPx: 1017
		},
		typeSpec: { family: 'source-serif-4', weight: 400, sizePx: 17, leadingPx: 26, columnPx: 320 },
		layout: { schema: 3, name: 'Front page', sections: [
			{ key: 'front', title: 'Front Page', span: 12, style: 'lead', blocks: [
				{ key: 'rail', style: 'brief' }
			] }
		] },
		items: [{
			sectionKey: 'front', position: 0, type: 'article', title: brief.headline,
			url: null, publishedAt: null, source: brief.source, reasons: [],
			display: { brief, label: 'In Brief' },
			placement: {
				page: 'A1', row: 8, col: 8, colSpan: 4, rowSpan: 4, lines: 4,
				blockKey: 'rail', role: 'main', part: 1, parts: 1,
				blockStart: 0, blockEnd: 0, continuesOnPage: 'B1', continuedFromPage: null
			}
		}]
	};
	const box = pageBox(edition)!;
	return render(PlacedSheet, { props: {
		page: placedPages(edition)[0], edition, width: 794, height: 1123,
		columns: box.columns, gutter: box.gutter_px, rows: box.rows,
		rowPx: box.row_px, x: 0, y: 0
	} }).body;
}

describe('compact brief drawing', () => {
	it('uses compact spacing only when the composer charged compact pixels', () => {
		expect(draw(true)).toMatch(/class="[^"]*compact-brief/);
	});

	it('keeps legacy brief spacing on editions without the compact marker', () => {
		expect(draw(false)).not.toMatch(/class="[^"]*compact-brief/);
	});
});
