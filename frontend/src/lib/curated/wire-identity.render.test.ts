import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';
import { render } from 'svelte/server';
import PageView from './Page.svelte';
import { frameOf, orderedPrimitives, textLines, type PagePlan } from './page-plan';
import { mapFramePage } from '../reader/frameContinuity';
import { seenItemIds } from '../reader/memory';
import type { ReaderGeom } from '../reader/readerModel';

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
		// One sheet per group, so a page's spread keys are just its own plan key.
		const geom = {
			mode: 'newspaper',
			desk: { groups: stored.pages.map((page) => ({ keys: [`P${page.n}`] })) }
		} as unknown as ReaderGeom;
		expect(frameOf(reader.full)).toEqual(frameOf(stored));
		for (const [index, page] of stored.pages.entries()) {
			const slice = reader.pages[index];
			expect(order(reader.full, reader.full.pages[index])).toEqual(order(stored, page));
			expect(order(slice, slice.pages[0])).toEqual(order(stored, page));
			expect(mapFramePage(reader.full, index, reader.full)).toBe(
				mapFramePage(stored, index, stored)
			);
			expect(mapFramePage(slice, 0, reader.full)).toBe(mapFramePage(stored, index, stored));
			const sliceGeom = {
				mode: 'newspaper',
				desk: { groups: slice.pages.map((candidate) => ({ keys: [`P${candidate.n}`] })) }
			} as unknown as ReaderGeom;
			expect(seenItemIds(geom, index, reader.full)).toEqual(seenItemIds(geom, index, stored));
			expect(seenItemIds(sliceGeom, 0, slice)).toEqual(seenItemIds(geom, index, stored));
		}
		// The fixture exercises `blocks` (frame continuity). `refs` (seen items) states the page
		// an edition prints an item on and is produced by a full edition, not the lead-only
		// fixture; state one on a copy so the reader helper is exercised without asking the
		// engine for a page it does not compose (the projection keeps refs: test_reader_plan.py).
		const blockPage = stored.pages.findIndex((page) => (page.blocks ?? []).length > 0);
		expect(blockPage).toBeGreaterThanOrEqual(0);
		expect(mapFramePage(stored, blockPage, stored)).not.toBeNull();
		const withRefs = structuredClone(stored);
		withRefs.pages[0].refs = { 'd-reading-r1': withRefs.pages[0].n };
		expect(seenItemIds(geom, 0, withRefs)).toContain('d-reading-r1');
		expect(reader.pages.flatMap((slice) => textLines(slice))).toEqual(textLines(stored));
	});
});
