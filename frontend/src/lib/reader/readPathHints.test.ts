import { describe, expect, it } from 'vitest';
import { CURATED_FIRST_SHEET_FACES, editionHeadHints } from './readPathHints';

describe('the edition head hints (read-path-1)', () => {
	it('preloads the plan and the first sheet faces on a curated edition', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: '/api/editions/ed-1/plan/a4',
			previous: 41
		});

		const fetchPreload = hints.preloads.find((hint) => hint.as === 'fetch');
		expect(fetchPreload).toMatchObject({
			rel: 'preload',
			href: '/api/editions/ed-1/plan/a4?page=1',
			as: 'fetch',
			crossorigin: 'use-credentials',
			media: '(min-width: 700px)'
		});
		const fonts = hints.preloads.filter((hint) => hint.as === 'font');
		expect(fonts.map((hint) => hint.href)).toEqual([...CURATED_FIRST_SHEET_FACES]);
		for (const font of fonts) {
			expect(font).toMatchObject({
				rel: 'preload',
				as: 'font',
				type: 'font/woff2',
				crossorigin: 'anonymous'
			});
		}
		expect(CURATED_FIRST_SHEET_FACES).toContain('/fonts/curated/fraunces-600-opsz44.woff2');
		expect(CURATED_FIRST_SHEET_FACES).toContain('/fonts/curated/newsreader-400-opsz16.woff2');
	});

	it('does not preload the curated plan or faces on a legacy edition', () => {
		const hints = editionHeadHints({ slug: 'demo', planUrl: null, previous: 41 });

		expect(hints.preloads.filter((hint) => hint.as === 'font')).toEqual([]);
		expect(hints.preloads.filter((hint) => hint.as === 'fetch')).toEqual([]);
	});

	it('speculates moderately for the one neighbouring edition only', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: null,
			previous: 41
		});

		expect(hints.speculation).not.toBeNull();
		const rules = JSON.parse(hints.speculation!) as {
			prefetch?: { urls: string[]; eagerness: string }[];
			prerender?: unknown;
		};
		expect(rules.prerender).toBeUndefined();
		expect(rules.prefetch).toEqual([
			{ urls: ['/papers/demo/editions/41'], eagerness: 'moderate' }
		]);
	});

	it('writes no speculation rule when there is no older edition', () => {
		const hints = editionHeadHints({ slug: 'demo', planUrl: null, previous: null });
		expect(hints.speculation).toBeNull();
	});
});
