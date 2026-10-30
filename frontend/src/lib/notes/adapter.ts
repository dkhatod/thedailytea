/**
 * The bridge between the product's note and the study's components.
 *
 * The study's `PropertiesEditor` and `CommandPalette` were written against
 * `StudyNote`, which carries `tags`, `sources` and `saved`. The product stores a
 * note as `{title, body, properties}` — deliberately, because `properties` is the
 * extension point the API defines (ADR-0025).
 *
 * So this file does the whole translation in one place: tags and sources live in
 * `properties` as ordinary records, and everything the study's components read is
 * derived from there. One adapter beats a second copy of either component.
 */
import type { KeptMaterial } from '../api/notes';
import type { StudyNote } from '../studies/notebook/model';
import type { StudyProperty } from '../studies/notebook/propertiesTypes';
import type { NoteDraft } from './syncQueue';

/** The property that carries a note's tags, so they survive a round trip. */
export const TAGS_PROPERTY = 'tags';
/** The property that carried a study note's attached source titles, if any. */
export const SOURCES_PROPERTY = 'sources';

const TYPES: StudyProperty['type'][] = ['text', 'list', 'number', 'checkbox', 'date', 'datetime'];

function asType(value: unknown): StudyProperty['type'] {
	return TYPES.includes(value as StudyProperty['type']) ? (value as StudyProperty['type']) : 'text';
}

/** Stored records, with the study's shape enforced. */
export function asStudyProperties(properties: Record<string, unknown>[]): StudyProperty[] {
	return properties.map((raw, index) => ({
		id: typeof raw.id === 'string' ? raw.id : `property-${index}`,
		name: typeof raw.name === 'string' ? raw.name : `Property ${index + 1}`,
		type: asType(raw.type),
		value: typeof raw.value === 'string' ? raw.value : String(raw.value ?? '')
	}));
}

function propertyValue(properties: Record<string, unknown>[], name: string): string | null {
	const found = properties.find(
		(raw) => typeof raw.name === 'string' && raw.name.toLowerCase() === name
	);
	if (!found) return null;
	return typeof found.value === 'string' ? found.value : String(found.value ?? '');
}

/**
 * The records the properties editor draws.
 *
 * Tags are excluded: the study's editor gives them their own token field, and showing
 * the record as a second row named "tags" duplicated the same field twice on screen.
 * Reads still see it (`tagsOf`), and writes put it back (`patchFromStudy`).
 */
export function asEditableProperties(properties: Record<string, unknown>[]): StudyProperty[] {
	return asStudyProperties(properties).filter(
		(property) => property.name.toLowerCase() !== TAGS_PROPERTY
	);
}

/** A note's tags, read from the property that carries them. */
export function tagsOf(properties: Record<string, unknown>[]): string[] {
	const raw = propertyValue(properties, TAGS_PROPERTY);
	if (!raw) return [];
	return raw
		.split(',')
		.map((tag) => tag.trim())
		.filter((tag) => tag.length > 0);
}

/** What the note is working from: the kept articles, and any titles it carries. */
export function sourcesOf(properties: Record<string, unknown>[], kept: KeptMaterial | null): string[] {
	const carried = propertyValue(properties, SOURCES_PROPERTY);
	const fromProperty = carried
		? carried
				.split(',')
				.map((title) => title.trim())
				.filter((title) => title.length > 0)
		: [];
	const fromKept = (kept?.sources ?? [])
		.map((source) => source.itemTitle)
		.filter((title): title is string => Boolean(title));
	return [...new Set([...fromKept, ...fromProperty])];
}

/**
 * Apply an edit to the one visible Sources list.
 *
 * A title the reader removed that is a real attachment becomes a `release` (the
 * caller detaches it on the server); everything else is carried as the `sources`
 * list property. This is what keeps attachment identity while showing a single
 * editable list: attached titles are never written into the property, so they are
 * never lost to a text edit.
 */
export function editSources(
	next: string[],
	attached: KeptMaterial['sources'],
	current: string[],
	properties: StudyProperty[]
): { release: string[]; properties: StudyProperty[] } {
	const release: string[] = [];
	for (const title of current) {
		if (next.includes(title)) continue;
		const match = attached.find((source) => source.itemTitle === title);
		if (match) release.push(match.itemId);
	}
	const attachedTitles = new Set(
		attached.map((source) => source.itemTitle).filter((title): title is string => Boolean(title))
	);
	const carried = next.filter((title) => !attachedTitles.has(title));
	const remaining = properties.filter((property) => property.name.toLowerCase() !== SOURCES_PROPERTY);
	if (carried.length) {
		remaining.push({ id: SOURCES_PROPERTY, name: SOURCES_PROPERTY, type: 'list', value: carried.join(', ') });
	}
	return { release, properties: remaining };
}

/** One product note as the study's components expect it. */
export function asStudyNote(note: NoteDraft, kept: KeptMaterial | null): StudyNote {
	return {
		id: note.key,
		linkId: note.id,
		title: note.title,
		body: note.body,
		tags: tagsOf(note.properties),
		sources: sourcesOf(note.properties, kept),
		// The study hides unsaved notes from search because a half-typed title is not
		// findable anyway. Here "saved" means "the server has accepted it", which is
		// exactly what the queue reports.
		saved: !note.pending && note.error === null,
		kept: (kept?.marks ?? []).map((mark) => mark.highlightId),
		properties: asEditableProperties(note.properties)
	};
}

/**
 * A study patch back as a product patch.
 *
 * Only `title`, `body` and `properties` exist on the wire. `tags` are folded back
 * into their property, and `sources` are the server's business: they are kept rows,
 * not a field a reader edits by hand.
 */
export function patchFromStudy(
	patch: Partial<StudyNote>,
	previous: Record<string, unknown>[] = []
): {
	title?: string;
	body?: string;
	properties?: Record<string, unknown>[];
} {
	const out: { title?: string; body?: string; properties?: Record<string, unknown>[] } = {};
	if (typeof patch.title === 'string') out.title = patch.title;
	if (typeof patch.body === 'string') out.body = patch.body;

	// Rebuild the stored list from whichever side changed, then always put the tags
	// back: the editor never sees that record, so it must never be able to drop it.
	const others = (patch.properties ?? asStudyProperties(previous))
		.filter((property) => property.name.toLowerCase() !== TAGS_PROPERTY)
		.map((property) => ({
			id: property.id,
			name: property.name,
			type: property.type,
			value: property.value
		}));
	const tags = patch.tags ?? tagsOf(previous);

	if (patch.properties || patch.tags) {
		out.properties = tags.length
			? [...others, { id: 'tags', name: TAGS_PROPERTY, type: 'list', value: tags.join(', ') }]
			: others;
	}
	return out;
}
