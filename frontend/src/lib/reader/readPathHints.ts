/**
 * The edition page's head hints (read-path-1, scout study §7.2b, §7.2d, §7.2f).
 *
 * Pure, so the tests can pin what lands in `<head>`:
 * - the curated plan starts downloading during HTML parse, not after hydration
 *   (`as="fetch"`, `crossorigin="use-credentials"` to match the reader's credentialed fetch,
 *   the reader's first sheet `?page=1` so the preload is the request the reader makes, and a
 *   media guard so a phone does not preload the A4 frame it will not draw);
 * - the two curated house faces of the first sheet (Fraunces display, Newsreader body) preload
 *   with the edition, not after the CSS asks for them;
 * - one moderate speculation rule prefetches the neighbouring older edition only — never
 *   the whole archive (20 links -> 19 prerendered was the rejected shape, §8 R4).
 */
import { readerPath } from '../paper/routes';

/** The curated house faces drawn on every first sheet (display/billing/furniture + body). */
export const CURATED_FIRST_SHEET_FACES = [
	'/fonts/curated/fraunces-600-opsz44.woff2',
	'/fonts/curated/newsreader-400-opsz16.woff2'
] as const;

export interface HeadHint {
	rel: 'preload';
	href: string;
	as?: 'fetch' | 'font';
	type?: string;
	crossorigin?: 'anonymous' | 'use-credentials';
	media?: string;
}

export interface EditionHintsInput {
	slug: string;
	/** `/api/editions/{id}/plan/a4` for a curated edition, null otherwise. */
	planUrl: string | null;
	/** The neighbouring older edition number, if the paper has one. */
	previous: number | null;
}

export interface EditionHints {
	preloads: HeadHint[];
	/** JSON for `<script type="speculationrules">`, or null when there is no neighbour. */
	speculation: string | null;
}

export function editionHeadHints(input: EditionHintsInput): EditionHints {
	const preloads: HeadHint[] = [];
	if (input.planUrl) {
		preloads.push({
			rel: 'preload',
			href: `${input.planUrl}?page=1`,
			as: 'fetch',
			crossorigin: 'use-credentials',
			media: '(min-width: 700px)'
		});
		for (const href of CURATED_FIRST_SHEET_FACES) {
			preloads.push({
				rel: 'preload',
				href,
				as: 'font',
				type: 'font/woff2',
				crossorigin: 'anonymous'
			});
		}
	}
	const speculation =
		input.previous === null
			? null
			: JSON.stringify({
					prefetch: [
						{ urls: [readerPath(input.slug, input.previous)], eagerness: 'moderate' }
					]
				});
	return { preloads, speculation };
}
