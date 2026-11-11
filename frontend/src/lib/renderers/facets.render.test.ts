/**
 * A look draws what the facets say, not what the raw item says (ADR-0039 §4).
 *
 * The item below carries deliberately different payload strings, so an
 * assertion on the facet value can only pass if the renderer reads facets.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Article from './Article.svelte';
import Release from './Release.svelte';
import StatusEvent from './StatusEvent.svelte';
import type { EditionItem } from '../layout/types';

const ITEM: EditionItem = {
	sectionKey: 'front',
	position: 0,
	type: 'article',
	title: 'The payload title',
	url: null,
	publishedAt: '2026-10-31T09:00:00+00:00',
	source: 'Local desk',
	summary: 'The payload summary.',
	image: { url: 'https://img.test/payload.png', alt: 'A payload picture' },
	reasons: [],
	facets: {
		title: 'The facet title',
		subtitle: 'Ada',
		art: { url: 'https://img.test/facet.png', aspect: [16, 9] },
		when: '2026-11-14T19:30:00+00:00',
		whenKind: 'published',
		summary: 'The facet summary.'
	}
};

function draw(component: typeof Article | typeof Release | typeof StatusEvent): string {
	return render(component, {
		props: { item: ITEM, style: 'lead', timezone: 'UTC', localDate: '2026-11-14' }
	}).body;
}

describe('looks draw from facets', () => {
	it('a story prints the facet headline, summary and picture', () => {
		const body = draw(Article);
		expect(body).toContain('The facet title');
		expect(body).not.toContain('The payload title');
		expect(body).toContain('The facet summary.');
		expect(body).toContain('https://img.test/facet.png');
		expect(body).not.toContain('https://img.test/payload.png');
		// Alt text and caption are not facets; they still come from the payload.
		expect(body).toContain('A payload picture');
	});

	it('a release prints the facet headline', () => {
		const body = draw(Release);
		expect(body).toContain('The facet title');
		expect(body).not.toContain('The payload title');
	});

	it('a status line prints the facet time, which is its own axis', () => {
		const body = draw(StatusEvent);
		expect(body).toContain('The facet title');
		expect(body).toContain('datetime="2026-11-14T19:30:00+00:00"');
		expect(body).not.toContain('2026-10-31T09:00:00+00:00');
	});
});
