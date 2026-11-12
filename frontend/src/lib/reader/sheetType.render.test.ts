/**
 * The sheet's body type is the plan's, and it is stated once.
 *
 * `mixed-day` a4 composes at 15px on a 22.5px row (`geometry.font_px`, `geometry.line_px`), and the
 * grid draws `rows x row_px` from that same box. The body read its size from a CSS variable the
 * reader computed elsewhere, so the row grid and the type over it had two authors: they agreed only
 * while the edition carried one type spec for every sheet.
 *
 * So this asks the drawn DOM two things. That the numbers are the plan's, on a sheet that states
 * 15/22.5 **and** on one that states a different pair — a hard-coded pair fails the second. And
 * that they come from the sheet, not from a global setting: the classes name `--sheet-body-px` and
 * `--sheet-row-px`, which only the sheet sets.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { placedPages } from '../layout/page';
import { editionFromPlan, type Plan } from '../layout/fromPlan';
import PlacedSheet from './PlacedSheet.svelte';

const geometry = (font_px: number, line_px: number) => ({
	page_w: 793.7,
	page_h: 1122.52,
	content_w: 657.64,
	content_h: 880.96,
	line_px,
	font_px
});

const page = {
	number: 1,
	role: 'front',
	item: 'item-00',
	opens: true,
	masthead_rows: 0,
	grid: { columns: 2, column_w: 316.82, gutter: 24, measure_w: 657.64, characters: 44.7 },
	regions: [
		{
			role: 'lead',
			span: 12,
			item: 'item-00',
			blocks: {
				title: 'The harbour at dawn',
				body: [{ kind: 'paragraph', text: 'Words on the page.', block: 0 }]
			}
		}
	]
};

/** The sheet the reader draws, as HTML. `typeSpec: null` drops the edition's frozen type. */
function draw(font_px: number, line_px: number, keepType = true): { html: string; style: string } {
	const plan = { schema: 1, title: 'The Daily Tea', geometry: geometry(font_px, line_px), pages: [page] } as unknown as Plan;
	const built = editionFromPlan(plan).edition;
	const edition = keepType ? built : { ...built, typeSpec: undefined };
	const drawn = placedPages(edition)[0];
	expect(drawn, 'the plan’s first page was not drawn').toBeTruthy();
	const html = render(PlacedSheet, {
		props: { page: drawn, edition, width: 794, height: 1123, x: 0, y: 0 }
	}).body;
	const style = /<article[^>]*style="([^"]*)"/.exec(html)?.[1] ?? '';
	return { html, style };
}

describe('the sheet’s body type', () => {
	it('draws the plan’s size and its row unit, not a pair of its own', () => {
		const { html, style } = draw(15, 22.5);
		expect(style).toContain('--sheet-body-px: 15px');
		expect(style).toContain('--sheet-row-px: 22.5px');
		// The body reads those two, so the same number sizes the type and the row it sits on.
		expect(html).toContain('text-[length:var(--sheet-body-px)]');
		expect(html).toContain('leading-(--sheet-row-px)');
		expect(html).not.toContain('var(--reader-size)');
	});

	it('draws a plan that states a different pair at its own numbers', () => {
		// A phone plan states a smaller page and a different pair; a constant fails here.
		const { style } = draw(16, 24);
		expect(style).toContain('--sheet-body-px: 16px');
		expect(style).toContain('--sheet-row-px: 24px');
	});

	it('keeps today’s rendering for an edition that states no type', () => {
		// No `typeSpec`: the box is the reader’s fallback, 17px on a 26px row, which is what the
		// sheet drew before the plan stated a type at all.
		const { style } = draw(15, 22.5, false);
		expect(style).toContain('--sheet-body-px: 17px');
		expect(style).toContain('--sheet-row-px: 26px');
	});
});
