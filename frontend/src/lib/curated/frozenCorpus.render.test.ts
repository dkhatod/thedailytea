import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PageView from './Page.svelte';
import { frameOf, type PagePlan } from './page-plan';
import { planKeyOfPage, planPageOf } from './reader';

interface Digest {
	pages: number;
	width: number;
	height: number;
	sha256: string;
}

interface FrozenFixture {
	readonly name: string;
	readonly url: URL;
	readonly expected: Digest;
}

const golden = JSON.parse(
	readFileSync(new URL('./fixtures/frozen-render-digests.json', import.meta.url), 'utf8')
) as Record<string, Digest>;

function fixture(name: string, url: URL): FrozenFixture {
	return { name, url, expected: golden[name] };
}

const fixtures: readonly FrozenFixture[] = [
	fixture('frontend/src/lib/curated/fixtures/lead.json', new URL('./fixtures/lead.json', import.meta.url)),
	fixture(
		'frontend/src/lib/curated/fixtures/parity-skeleton.json',
		new URL('./fixtures/parity-skeleton.json', import.meta.url)
	),
	fixture(
		'frontend/src/lib/server/fixtures/placed-plan.json',
		new URL('../server/fixtures/placed-plan.json', import.meta.url)
	),
	fixture(
		'backend/tests/fixtures/plan_demo.json',
		new URL('../../../../backend/tests/fixtures/plan_demo.json', import.meta.url)
	),
	fixture(
		'backend/tests/fixtures/plan_artpaper.json',
		new URL('../../../../backend/tests/fixtures/plan_artpaper.json', import.meta.url)
	),
	fixture(
		'backend/tests/curated_fixture/lead-v1.json',
		new URL('../../../../backend/tests/curated_fixture/lead-v1.json', import.meta.url)
	)
];

function draw(plan: PagePlan, pageIndex: number): string {
	const page = plan.pages[pageIndex];
	return render(PageView, {
		props: {
			page,
			plan,
			frame: frameOf(plan),
			first: page.n === 1,
			interactive: true,
			interactiveItems: []
		}
	}).body;
}

describe('the committed frozen page plans render byte-identically from the plan alone', () => {
	it('covers every fixture page with a sheet key and a rendered page', () => {
		for (const frozen of fixtures) {
			const plan = JSON.parse(readFileSync(frozen.url, 'utf8')) as PagePlan;
			expect(plan.schema_version, frozen.name).toEqual(expect.any(String));
			expect(plan.pages.length, frozen.name).toBe(frozen.expected.pages);
			const seen = new Set<number>();
			for (const page of plan.pages) {
				expect(seen.has(page.n), `${frozen.name} duplicate page ${page.n}`).toBe(false);
				seen.add(page.n);
				expect(planPageOf(plan, planKeyOfPage(page.n)), `${frozen.name} key P${page.n}`).toBe(page);
			}
		}
	});

	it("keeps each fixture's page render bytes equal to the recorded frozen digest", () => {
		for (const frozen of fixtures) {
			const plan = JSON.parse(readFileSync(frozen.url, 'utf8')) as PagePlan;
			const frame = frameOf(plan);
			expect([frame.width_px, frame.height_px], frozen.name).toEqual([
				frozen.expected.width,
				frozen.expected.height
			]);
			const hash = createHash('sha256');
			for (let index = 0; index < plan.pages.length; index += 1) {
				const html = draw(plan, index);
				expect(html, frozen.name).toContain('class="curated-page');
				expect(html, frozen.name).not.toContain('placed-sheet');
				hash.update(html);
			}
			expect(hash.digest('hex'), frozen.name).toBe(frozen.expected.sha256);
		}
	});
});
