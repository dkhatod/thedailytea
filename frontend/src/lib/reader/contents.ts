/**
 * The contents list (docs/reader-design.md §8).
 *
 * People skim a paper to see what is in it and what is left. Thumbnails cannot
 * do that at shelf scale, so the toolbar's page label opens this instead: every
 * story in today's paper, grouped by section, in reading order, each pointing at
 * the page that carries it.
 */
import { lettersOf } from './groups';
import type { DrawnPage } from '../layout/page';

export interface ContentsEntry {
	/** Stable across re-renders and usable as a read-state key. */
	key: string;
	title: string;
	/** The page the story starts on. */
	page: string;
	sectionKey: string;
}

export interface ContentsSection {
	sectionKey: string;
	letter: string;
	entries: ContentsEntry[];
}

export function contentsOf(pages: DrawnPage[]): ContentsSection[] {
	const sections = new Map<string, ContentsSection>();
	for (const page of pages) {
		for (const { item, placement } of page.items) {
			// A continuation is not a second story.
			if ((placement.part ?? 1) > 1) continue;
			const title = item.title?.trim();
			if (!title) continue;
			const sectionKey = item.sectionKey || page.sectionKey;
			let section = sections.get(sectionKey);
			if (!section) {
				section = {
					sectionKey,
					letter: lettersOf([page.key])[0] ?? '',
					entries: []
				};
				sections.set(sectionKey, section);
			}
			section.entries.push({
				key: `${page.key}:${item.position}`,
				title,
				page: page.key,
				sectionKey
			});
		}
	}
	return [...sections.values()];
}
