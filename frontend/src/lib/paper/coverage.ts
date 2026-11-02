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

/** The channels a section's tags name on this source: why it prints here. */
export function tagReach(section: Section, source: RoutedSource): string[] {
	const tags = section.feed?.tags ?? [];
	return (source.channels ?? []).filter((channel) =>
		tags.some((tag) => match(channel, tag))
	);
}

export interface SourceGroups<T extends RoutedSource> {
	/** Chosen by alias, and no tag of the section's reaches it: a real exception. */
	pinned: T[];
	/** Reached by the section's tags, so it prints here without being named. */
	reached: T[];
	/** Neither: it prints here only if the reader pins it. */
	others: T[];
	/** No tags means no routing to explain, so the picker shows one list. */
	single: boolean;
}

/**
 * Group a section's source choices by *why* they are in it (TASK-DK0107).
 *
 * A section routes by tag, so the useful question in the picker is not "which
 * is this source's name" but "does this section already print it?". The groups
 * answer that, and the exception list — sources no tag reaches — is the one the
 * reader scrolls past, so the surface can fold it.
 */
export function groupSources<T extends RoutedSource>(
	section: Section,
	sources: T[],
	options: { query?: string; text?: (source: T) => string } = {}
): SourceGroups<T> {
	const chosen = new Set(section.feed?.aliases ?? []);
	const tags = section.feed?.tags ?? [];
	const query = (options.query ?? '').trim().toLowerCase();
	const text = options.text ?? ((source: T) => `${source.alias} ${(source.channels ?? []).join(' ')}`);

	const groups: SourceGroups<T> = { pinned: [], reached: [], others: [], single: tags.length === 0 };
	for (const source of sources) {
		if (query && !text(source).toLowerCase().includes(query)) continue;
		if (!tags.length) {
			chosen.has(source.alias) ? groups.pinned.push(source) : groups.others.push(source);
		} else if (tagReach(section, source).length) {
			groups.reached.push(source);
		} else if (chosen.has(source.alias)) {
			groups.pinned.push(source);
		} else {
			groups.others.push(source);
		}
	}
	return groups;
}

/** One sentence about a section's reach, in the reader's words. */
export function describeReach(reach: SectionReach): string {
	if (reach.sources === 0) return 'No source prints here yet.';
	// The verb agrees with the count: "1 source reaches", "2 sources reach".
	return `${reach.sources} ${reach.sources === 1 ? 'source reaches' : 'sources reach'} this section.`;
}
