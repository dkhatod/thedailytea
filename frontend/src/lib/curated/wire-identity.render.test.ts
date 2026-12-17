import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import PageView from './Page.svelte';
import { frameOf, orderedPrimitives, textLines, type PagePlan } from './page-plan';
import { mapFramePage } from '../reader/frameContinuity';

/**
 * Proof of identity (ADR-0197): the DOM drawn from the projected + split plan is the
 * DOM drawn from the stored plan.
 *
 * `lead.json` is the stored plan (its ledger, findings, fit records and contract-only
 * primitive fields intact). `lead-reader.json` is the server projection + its per-page
 * slices, pinned to `backend/app/services/reader_plan.py` by
 * `backend/tests/test_reader_plan.py`; it may not drift from the server.
 */
const stored = JSON.parse(
	readFileSync(new URL('./fixtures/lead.json', import.meta.url), 'utf8')
) as PagePlan;
const reader = JSON.parse(
	readFileSync(new URL('./fixtures/lead-reader.json', import.meta.url), 'utf8')
) as { full: PagePlan; pages: PagePlan[] };

function draw(plan: PagePlan, pageIndex: number): string {
	const page = plan.pages[pageIndex];
	return render(PageView, {
		props: {
			page,
			plan,
			frame: frameOf(plan),
			first: page.n === 1,
			interactive: true,
			interactiveItems: page.primitives.map((primitive) => primitive.item_id ?? '')
		}
	}).body;
}

describe('the projected + split page plan draws the stored plan', () => {
	it('draws every page identically with the projection and its one-page slice', () => {
		expect(reader.pages).toHaveLength(stored.pages.length);
		for (const [index, page] of stored.pages.entries()) {
			const slice = reader.pages[index];
			expect(slice.pages).toHaveLength(1);
			expect(slice.pages[0].n).toBe(page.n);
			expect(draw(reader.full, index)).toBe(draw(stored, index));
			expect(draw(slice, 0)).toBe(draw(stored, index));
		}
	});

	it('answers the same document when the slices are assembled', () => {
		const assembled: PagePlan = {
			...reader.full,
			pages: reader.pages.flatMap((slice) => slice.pages),
			reading_order: reader.pages.flatMap((slice) => slice.reading_order ?? [])
		};
		expect(assembled).toEqual(reader.full);
		expect(assembled.page_count).toBe(stored.pages.length);
	});

	it('keeps the reader helpers identical: order, frame, text lines, frame continuity', () => {
		const order = (plan: PagePlan, page: PagePlan['pages'][number]) =>
			orderedPrimitives(plan, page).map((primitive) => [
				primitive.type,
				primitive.role,
				primitive.x_px,
				primitive.y_px,
				primitive.w_px,
				primitive.h_px,
				primitive.item_id ?? null
			]);
		expect(frameOf(reader.full)).toEqual(frameOf(stored));
		for (const [index, page] of stored.pages.entries()) {
			const slice = reader.pages[index];
			expect(order(reader.full, reader.full.pages[index])).toEqual(order(stored, page));
			expect(order(slice, slice.pages[0])).toEqual(order(stored, page));
			expect(mapFramePage(reader.full, index, reader.full)).toBe(
				mapFramePage(stored, index, stored)
			);
		}
		expect(reader.pages.flatMap((slice) => textLines(slice))).toEqual(textLines(stored));
	});
});
