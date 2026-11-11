/**
 * The close sheet paints what the plan states: its counts and its ledger (TASK-DK0342).
 *
 * A reviewer read the live DOM and found "This edition" and nothing else, while the plan's close
 * page carried `counts {edition_pages, blocks, pictures, held}`, `note`, `archive` and `list`. The
 * data existed and the sheet did not paint it.
 *
 * The counts are asserted *and* the plan is mutated: a test that only matched a string would pass
 * with the string hard-coded, so one count changes and the painted text must change with it.
 */
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { editionFromPlan, type Plan } from '../layout/fromPlan';
import { placedPages } from '../layout/page';
import PlacedSheet from './PlacedSheet.svelte';

const PLAN = JSON.parse(
	readFileSync(path.join(process.cwd(), '../harness-local/slice/out/mixed-day/plan-a4.json'), 'utf8')
) as Plan;

const text = (html: string) => html.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();

function paintClose(plan: Plan): string {
	const edition = editionFromPlan(plan).edition;
	const page = placedPages(edition).find((row) => row.key === `A${plan.pages.length}`);
	expect(page, 'the close page is drawn').toBeTruthy();
	return text(
		render(PlacedSheet, {
			props: { page: page!, edition, width: 794, height: 1123, x: 0, y: 0 }
		}).body
	);
}

describe('the close sheet', () => {
	it('paints the plan’s counts', () => {
		const close = PLAN.pages[PLAN.pages.length - 1] as unknown as {
			counts?: { edition_pages?: number; blocks?: number; held?: number };
		};
		const counts = close.counts ?? {};
		const painted = paintClose(PLAN);
		expect(painted).toContain('This edition');
		expect(painted).toContain(`${counts.edition_pages} pages`);
		expect(painted).toContain(`${counts.blocks} source blocks`);
		expect(painted).toContain(`${counts.held} held`);
	});

	it('binds the counts to the plan, not to a string in the test', () => {
		const mutated = JSON.parse(JSON.stringify(PLAN)) as Plan & {
			pages: { counts?: { blocks?: number } }[];
		};
		const last = mutated.pages[mutated.pages.length - 1];
		const before = paintClose(PLAN);
		last.counts = { ...(last.counts ?? {}), blocks: 999 };
		const after = paintClose(mutated);
		expect(after).toContain('999 source blocks');
		expect(before).not.toContain('999 source blocks');
	});
});
