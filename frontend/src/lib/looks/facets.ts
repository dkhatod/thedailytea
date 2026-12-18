/**
 * Facets the page draws, and the envelope view the edition fixtures still need.
 *
 * A real read carries `facets` (ADR-0039 §4; `TASK-DK0092`). The stored
 * editions in `server/fixtures` and the tests written against them are JSON,
 * so most have none; `facetsOf` builds the same view from the envelope fields
 * they do carry. That fallback adds no per-type rule — an article is the only
 * shape those fixtures have — so it cannot drift from the adapters.
 */
import type { EditionItem, Facets } from '../layout/types';

export function facetsOf(item: EditionItem): Facets {
	if (item.facets) return item.facets;
	return {
		title: item.title ?? '',
		subtitle: item.byline,
		// The fixtures record no picture size; 4:3 is the plate a story draws
		// today, and only a look that boxes its own art (TASK-DK0093) reads it.
		art: item.image?.url ? { url: item.image.url, aspect: [4, 3] } : undefined,
		when: item.publishedAt ?? undefined,
		whenKind: 'published',
		summary: item.summary
	};
}
