/**
 * The evidence an Atlas is drawn from.
 *
 * Every field here is a record the product keeps today, or is labelled
 * `simulated`. The Atlas never invents a date: a follow date is not here
 * because unfollowing deletes it (docs/data-model.md, "what a paper can
 * prove"). The first time a source printed in this paper is provable, so
 * that is the only "arrival" the chart draws.
 *
 * Reasons follow the repository contract: `{kind, code, params}`, never prose.
 */

export type Reason = { kind: string; code: string; params: Record<string, string | number> };

export interface Shelf {
	id: string;
	name: string;
	/** Present when the shelf is one of the paper's sections (a style row). */
	desk?: string;
	/** Designer-tuned colour key into the shelf palette. Data, not procedure. */
	hue: string;
}

export interface SourceRecord {
	id: string;
	name: string;
	/** The shelf this source is filed under today. Filing has no history. */
	shelfId: string | null;
	kind: 'feed' | 'video' | 'podcast' | 'newsletter' | 'news' | 'listing';
	/** Followed by this paper now. */
	followed: boolean;
	/**
	 * When the CURRENT link row was made. NOT a follow date: an unfollow and
	 * refollow resets it. Drawn only as "linked since", never as "followed since".
	 */
	linkCreatedAt: string | null;
	health: 'ok' | 'quiet' | 'failing';
	priority: 1 | 2 | 3 | 4 | 5;
	/** Source-stated topic words, when the source states any. */
	topics: string[];
}

export interface Appearance {
	id: string;
	itemId: string;
	editionNumber: number;
	/** The edition's local date. */
	date: string;
	sourceId: string;
	/** The section as it printed, which may differ from today's filing. */
	sectionKey: string;
	title: string;
	author: string | null;
	place: string | null;
	summary?: string;
	url?: string;
	/** A cut-out picture exists for this piece (bytes are not part of evidence). */
	picture: { subject: string; tone: string } | null;
	/** The printed version, so a kept passage can be traced to where it printed. */
	itemVersionId?: string;
	/** Topic words the source itself states for this piece, when it states any. */
	topics: string[];
	reasons: Reason[];
}

export interface Highlight {
	id: string;
	appearanceId: string | null;
	itemTitle: string;
	sourceId: string | null;
	date: string;
	colour: 'amber' | 'sky' | 'rose' | 'sage';
	quote: string;
	note: string | null;
}

export interface NoteRecord {
	id: string;
	title: string;
	date: string;
	highlightIds: string[];
	/** Items the note names as sources. */
	itemIds: string[];
}

export interface EditionRecord {
	number: number;
	date: string;
	itemCount: number;
}

export interface Suggestion {
	id: string;
	name: string;
	kind: SourceRecord['kind'];
	reason: Reason;
	/** Where it would sit: the term it is nearest to. */
	nearTerm: string;
	simulated: true;
}

export interface Evidence {
	paper: { slug: string; name: string };
	/** "Now" for the drawing. Fixed in fixtures so a picture is reproducible. */
	now: string;
	shelves: Shelf[];
	sources: SourceRecord[];
	editions: EditionRecord[];
	appearances: Appearance[];
	highlights: Highlight[];
	notes: NoteRecord[];
	suggestions: Suggestion[];
	/** What the loader could not read, stated rather than hidden. */
	limits: string[];
	/** Set when only the latest editions were read: earlier printing is not drawn, and "first printed" may be earlier. */
	window?: { truncated: boolean; editionsRead: number; fromDate: string | null; gaps?: number[] };
}
