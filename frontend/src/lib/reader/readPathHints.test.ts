import { describe, expect, it } from 'vitest';
import type { FrameSelection } from '../layout/frames';
import { CURATED_FIRST_SHEET_FACES, editionHeadHints } from './readPathHints';

const FRAMES: FrameSelection = [
	{ frameId: 'a4', minWidthPx: 700 },
	{ frameId: 'phone', minWidthPx: 0 }
];

function matchesWidth(media: string | undefined, width: number): boolean {
	if (!media) return true;
	const lower = media.match(/\(min-width: (\d+)px\)/);
	const upper = media.match(/\(width < (\d+)px\)/);
	return (!lower || width >= Number(lower[1])) && (!upper || width < Number(upper[1]));
}

describe('the edition head hints (read-path-1)', () => {
	it('preloads each declared frame plan for its viewport range and the first sheet faces', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: '/api/editions/ed-1/plan/a4',
			frames: FRAMES,
			previous: 41
		});

		const fetchPreloads = hints.preloads.filter((hint) => hint.as === 'fetch');
		expect(fetchPreloads).toEqual([
			{
				rel: 'preload',
				href: '/api/editions/ed-1/plan/phone?page=1',
				as: 'fetch',
				crossorigin: 'use-credentials',
				media: '(width < 700px)'
			},
			{
				rel: 'preload',
				href: '/api/editions/ed-1/plan/a4?page=1',
				as: 'fetch',
				crossorigin: 'use-credentials',
				media: '(min-width: 700px)'
			}
		]);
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

	it('preloads a third declared frame and partitions every width without dual downloads', () => {
		const frames: FrameSelection = [
			{ frameId: 'tablet', minWidthPx: 1000 },
			{ frameId: 'phone', minWidthPx: 0 },
			{ frameId: 'a4', minWidthPx: 700 }
		];
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: '/api/editions/ed-1/plan/a4',
			frames,
			previous: null
		});
		const fetchPreloads = hints.preloads.filter((hint) => hint.as === 'fetch');
		expect(fetchPreloads.map((hint) => [hint.href, hint.media])).toEqual([
			['/api/editions/ed-1/plan/phone?page=1', '(width < 700px)'],
			['/api/editions/ed-1/plan/a4?page=1', '(min-width: 700px) and (width < 1000px)'],
			['/api/editions/ed-1/plan/tablet?page=1', '(min-width: 1000px)']
		]);
		for (const width of [1, 390, 699, 700, 701, 999, 1000, 1440]) {
			expect(fetchPreloads.filter((hint) => matchesWidth(hint.media, width))).toHaveLength(1);
		}
	});

	it('preloads the one declared frame with no media guard', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: '/api/editions/ed-1/plan/a4',
			frames: [{ frameId: 'a4', minWidthPx: 0 }],
			previous: null
		});
		const fetchPreloads = hints.preloads.filter((hint) => hint.as === 'fetch');
		expect(fetchPreloads).toHaveLength(1);
		expect(fetchPreloads[0]).toMatchObject({
			href: '/api/editions/ed-1/plan/a4?page=1',
			crossorigin: 'use-credentials'
		});
		expect(fetchPreloads[0].media).toBeUndefined();
	});

	it('does not preload a plan for a missing or invalid declaration', () => {
		const cases: (FrameSelection | null)[] = [
			null,
			[
				{ frameId: 'phone', minWidthPx: 0 },
				{ frameId: 'a4', minWidthPx: 0 }
			]
		];
		for (const frames of cases) {
			const hints = editionHeadHints({
				slug: 'demo',
				planUrl: '/api/editions/ed-1/plan/a4',
				frames,
				previous: null
			});
			expect(hints.preloads.filter((hint) => hint.as === 'fetch')).toEqual([]);
		}
	});

	it('does not preload the curated plan or faces on a legacy edition', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: null,
			frames: FRAMES,
			previous: 41
		});

		expect(hints.preloads.filter((hint) => hint.as === 'font')).toEqual([]);
		expect(hints.preloads.filter((hint) => hint.as === 'fetch')).toEqual([]);
	});

	it('speculates moderately for the one neighbouring edition only', () => {
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: null,
			frames: null,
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
		const hints = editionHeadHints({
			slug: 'demo',
			planUrl: null,
			frames: null,
			previous: null
		});
		expect(hints.speculation).toBeNull();
	});
});
