import type { StudyProperty } from './propertiesTypes';

/**
 * The bibliographic shape of a source note.
 *
 * A source note is an anchor for something you read, not a copy of it: the
 * article text stays in the append-only reader. Everything here is either
 * something the app can fill from the article itself — title, authors,
 * publication, dates, url, highlight count — or the two lines only you can
 * write. Nothing else earns a field.
 */
export interface SourceField {
	name: string;
	type: StudyProperty['type'];
	/** Shown as the placeholder so a new note is self-explaining. */
	example: string;
	required: boolean;
	hint: string;
	/** True when the app can derive it from the article. */
	automatic: boolean;
}

export const SOURCE_FIELDS: SourceField[] = [
	{ name: 'sourceType', type: 'text', example: 'article', required: true, automatic: true, hint: 'article · book · paper · podcast · video · newsletter · talk' },
	{ name: 'authors', type: 'list', example: 'Mira Ellis', required: true, automatic: true, hint: 'One per value; each becomes a link to that author’s note' },
	{ name: 'publication', type: 'text', example: 'The Quiet Hours', required: false, automatic: true, hint: 'Outlet, journal or publisher' },
	{ name: 'published', type: 'date', example: '2026-10-24', required: false, automatic: true, hint: 'When it appeared, not when you read it' },
	{ name: 'accessed', type: 'date', example: '2026-10-25', required: false, automatic: true, hint: 'When you read it — matters for changing pages' },
	{ name: 'url', type: 'text', example: 'https://example.com/essay', required: false, automatic: true, hint: 'Canonical link, if one exists' },
	{ name: 'highlights', type: 'number', example: '3', required: false, automatic: true, hint: 'Kept annotations, maintained by the app' },
	{ name: 'summary', type: 'text', example: 'Endings give attention somewhere to stop.', required: false, automatic: false, hint: 'One line you could quote back to yourself' },
	{ name: 'whyKept', type: 'text', example: 'The distinction between a stopping point and a limit.', required: false, automatic: false, hint: 'Why this earned a note instead of a bookmark' }
];

/** The vault note an author belongs to. Undefined names have no note yet. */
export function authorNoteName(name: string): string {
	return name.trim().replace(/\s+/g, ' ');
}

/** An author reads as a link, so the graph can grow an author note later. */
export function authorLink(name: string): string {
	const cleaned = authorNoteName(name);
	return cleaned ? `[[${cleaned}]]` : '';
}

/**
 * Frontmatter for a source note, in a fixed order so vault diffs stay readable.
 * Authors are written as links; Obsidian resolves them and creates the author
 * note on demand, so no author note has to exist up front.
 */
export function sourceFrontmatter(record: Record<string, string | undefined>): Record<string, string | string[]> {
	// Only a note that records a source is a source note; the rest are plain notes.
	const ordered: Record<string, string | string[]> = { type: record.sourceType?.trim() ? 'source' : 'note' };
	for (const field of SOURCE_FIELDS) {
		const value = record[field.name];
		if (value === undefined || value === '') continue;
		if (field.name === 'authors') {
			ordered.authors = value.split(',').map((name) => authorLink(name)).filter(Boolean);
			continue;
		}
		ordered[field.name] = value;
	}
	return ordered;
}

/** Fields a source note must fill before it is worth promoting. */
export function missingRequired(record: Record<string, string | undefined>): string[] {
	return SOURCE_FIELDS.filter((field) => field.required && !record[field.name]?.trim()).map((field) => field.name);
}
