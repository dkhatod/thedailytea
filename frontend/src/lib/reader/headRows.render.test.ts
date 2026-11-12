/**
 * The head's wrapper is drawn where the placement prints a head, and nowhere else.
 *
 * The plan states a head per *region*, and a continuation's region states one the sheet never
 * prints (a running head of two lines). Wrapping that in a box charged the body for rows it
 * never drew: on mixed-day a4 pages 2-7 an empty 95px wrapper pushed column 1 down into the
 * region below and the audit read three new `reader.text-overlap` findings. So this asks the
 * drawn DOM, not the plan: no head drawn, no wrapper.
 *
 * The line box is the plan's `head.line_px`, and `104 x 1.04 = 108.16` is the derivation that
 * once drew four lines against a charged three, so the fixture makes the two disagree.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { placedPages } from '../layout/page';
import { editionFromPlan, type Plan } from '../layout/fromPlan';
import PlacedSheet from './PlacedSheet.svelte';

const head = {
	step: 'display',
	px: 104,
	lines: 3,
	line_px: 112.67,
	deck_h_px: 33.5,
	attribution_px: 15,
	h_px: 386.5,
	measure_px: 439.9
};

const page = (number: number, role: string, continued: boolean) => ({
	number,
	role,
	item: 'item-00',
	opens: !continued,
	continued,
	head_px: 104,
	masthead_rows: 0,
	grid: { columns: 1, column_w: 439.89, gutter: 0, measure_w: 439.89, characters: 62 },
	regions: [
		{
			role: continued ? 'continuation' : 'lead',
			span: 12,
			item: 'item-00',
			continued,
			head: { ...head, ...(continued ? { lines: 2, line_px: 47.5, deck_h_px: 0, attribution_px: 0, h_px: 95 } : {}) },
			blocks: {
				title: 'The harbour at dawn',
				source: 'The Gazette',
				deck: 'A deck the source stated',
				body: [{ kind: 'paragraph', text: 'Words on the page.', block: 0 }]
			}
		}
	]
});

const plan = (pages: ReturnType<typeof page>[]) =>
	({
		schema: 1,
		title: 'The Daily Tea',
		geometry: { page_w: 793.7, page_h: 1122.52, content_w: 657.64, content_h: 880.96, line_px: 22.5, font_px: 15 },
		pages
	}) as unknown as Plan;

/** The sheet the reader draws for page `at`. */
function draw(pages: ReturnType<typeof page>[], at: number): string {
	const edition = editionFromPlan(plan(pages)).edition;
	const drawn = placedPages(edition)[at];
	expect(drawn, `page ${at + 1} was not drawn`).toBeTruthy();
	return render(PlacedSheet, {
		props: { page: drawn, edition, width: 794, height: 1123, x: 0, y: 0 }
	}).body;
}

describe('the head’s rows', () => {
	it('draws the plan’s head, at the plan’s measure, line box and box', () => {
		const body = draw([page(1, 'front', false)], 0);
		expect(body).toMatch(/class="[^"]*head-rows/);
		// The head's own measure, not the container's.
		expect(body).toContain('width: 439.9px');
		// The height the page charged (`h_px`) is a charge, not a drawing instruction: the type
		// draws 482.6 where the plan charged 608.8, and forcing the box moved the body 126px.
		expect(body).not.toContain('height: 386.5px');
		expect(body).toContain('font-size: 104px');
		// The plan's line box, which is not 104 x 1.04.
		expect(body).toContain('line-height: 112.67px');
		expect(body).not.toContain('line-height: 1.04');
	});

	it('draws no wrapper for a continuation the plan states a head for', () => {
		// Page 2 of mixed-day a4: the region states `measure_px 657.6` and `h_px 95`, and the
		// sheet prints the body alone. A wrapper here is 95px of empty box over the region below.
		const body = draw([page(1, 'front', false), page(2, 'reading', true)], 1);
		// The page drew: its body is there, so the wrapper's absence is a fact, not an empty page.
		expect(body).toContain('Words on the page.');
		expect(body).not.toContain('head-rows');
		expect(body).not.toContain('width: 657.6px');
	});

	it('draws no wrapper for a region that states no head at all', () => {
		const bare = { ...page(2, 'reading', true) };
		bare.regions = [{ ...bare.regions[0], head: null } as never];
		const body = draw([page(1, 'front', false), bare], 1);
		expect(body).not.toContain('head-rows');
	});

	it('falls back to the role’s leading when the plan states no line box', () => {
		const bare = { ...page(1, 'front', false) };
		bare.regions = [{ ...bare.regions[0], head: { px: 104, lines: 3 } } as never];
		const body = draw([bare], 0);
		expect(body).toContain('font-size: 104px');
		expect(body).toContain('line-height: 1.04');
	});
});
