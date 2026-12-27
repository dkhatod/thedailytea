import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import { PLACED, PLACED_PLAN } from '../server/fixtures';
import { placedPages } from '../layout/page';
import { planPages } from '../curated/reader';
import Sheet from './Sheet.svelte';

describe('a sheet draws only from a page plan', () => {
	it('draws no legacy placed sheet when the edition has no plan', () => {
		const page = placedPages(PLACED)[0];
		const html = render(Sheet, {
			props: { page, edition: PLACED, width: 794, height: 1123 }
		}).body;
		expect(html).not.toContain('placed-sheet');
		expect(html).not.toMatch(/<(article|section|div)/);
	});

	it('draws the curated page and its interactive title from the plan', () => {
		const edition = { ...PLACED, pagePlan: PLACED_PLAN };
		const page = planPages(PLACED_PLAN)[0];
		const html = render(Sheet, {
			props: { page, edition, width: 794, height: 1123, off: true, ready: true, interactive: true }
		}).body;
		expect(html).toContain('class="curated-sheet');
		expect(html).toContain('data-sheet="P1"');
		expect(html).toContain('is-off');
		expect(html).toContain('is-ready');
		expect(html).toContain('data-article-control="town-article"');
	});
});
