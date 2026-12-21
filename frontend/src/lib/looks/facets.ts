// why: facetsOf falls back to the fixture envelope shape without adding a per-type rule · ADR-0093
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
