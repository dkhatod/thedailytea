/**
 * What the routing rules actually let print (TASK-DK0102).
 *
 * At a few hundred sources, a settings page can show every checkbox. At
 * thousands it cannot, and the failure mode is silence: a source no section
 * selects never prints, and nothing says so. These counts are the honest
 * answer — the same rule the composer uses (`services/compose.py`,
 * `_feed_match`), computed for the draft the reader is editing.
 *
 * Pure, so the counts are unit-tested without a page.
 */
import type { Section } from './layout';

export interface RoutedSource {
	alias: string;
	channels: string[];
}

export interface SectionReach {
	key: string;
	title: string;
	/** Sources this section selects today. */
	sources: number;
}

export interface Coverage {
	/** Sources at least one section selects. */
	routed: number;
	/** Sources no section selects: they will not print. */
	silent: RoutedSource[];
	/** Per section, in layout order. */
	sections: SectionReach[];
}

function match(one: string, other: string): boolean {
	return one.trim().toLowerCase() === other.trim().toLowerCase();
}

/** Whether a section's feed selects this source. Mirrors the composer. */
export function sectionTakes(section: Section, source: RoutedSource): boolean {
	const aliases = section.feed?.aliases ?? [];
	const tags = section.feed?.tags ?? [];
	// No source named: every source is in (design §3.2, `Feed.all_sources`).
	if (aliases.length === 0 && tags.length === 0) return true;
	if (aliases.includes(source.alias)) return true;
	return tags.some((tag) => source.channels.some((channel) => match(channel, tag)));
}

export function coverageOf(sections: Section[], sources: RoutedSource[]): Coverage {
	const reaches = sections.map((section) => ({
		key: section.key,
		title: section.title,
		taken: sources.filter((source) => sectionTakes(section, source))
	}));
	const routed = new Set(reaches.flatMap((reach) => reach.taken.map((source) => source.alias)));
	return {
		routed: routed.size,
		silent: sources.filter((source) => !routed.has(source.alias)),
		sections: reaches.map((reach) => ({
			key: reach.key,
			title: reach.title,
			sources: reach.taken.length
		}))
	};
}

/** One sentence about a section's reach, in the reader's words. */
export function describeReach(reach: SectionReach): string {
	if (reach.sources === 0) return 'No source prints here yet.';
	return `${reach.sources} ${reach.sources === 1 ? 'source' : 'sources'}`;
}
