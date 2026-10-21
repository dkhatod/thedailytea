/**
 * The shape the edition page renders (docs/schema.md §3.4,
 * docs/layout-and-rendering.md).
 *
 * TEMPORARY: this is written by hand to mirror the schema. ARCHITECTURE.md §4
 * says the frontend uses a TS client generated from OpenAPI; that pipeline does
 * not exist yet. When the read endpoint and generated client land, replace this
 * file with the generated types and change only `lib/server/editions.ts`.
 *
 * Media, bylines and platform names are optional: the docs do not define their
 * payload keys yet, so the page draws them only when an item carries them.
 */

/** Closed enum (layout-and-rendering.md §2). An unknown style falls back to `list`. */
export type SectionStyle = 'lead' | 'list' | 'grid' | 'compact';

export interface LayoutSection {
	key: string;
	title: string;
	/** 1 to 12 columns on the flow grid. */
	span: number;
	style: string;
	/** Shown when the section is empty. Without it the section collapses. */
	empty?: string;
}

export interface FrozenLayout {
	schema: number;
	name: string;
	sections: LayoutSection[];
}

/** `{kind, code, params}` as stored in `edition_items.reasons`. Stored, not shown yet. */
export interface Reason {
	kind: string;
	code: string;
	params: Record<string, unknown>;
}

export interface EditionItem {
	sectionKey: string;
	position: number;
	/** `article`, `release`, `status_event`, or a plugin type (generic fallback). */
	type: string;
	title: string | null;
	url: string | null;
	/** ISO 8601 UTC, or null when the source gave no date. */
	publishedAt: string | null;
	/** The source's own display name, from the edition's frozen source snapshot. */
	source: string;
	/** The platform the source lives on ("Substack", "YouTube"), when known. */
	platform?: string;
	/** The creator or author, when the source gives one. */
	byline?: string;
	/** Shown only when present. The payload key is not defined in the docs yet. */
	summary?: string;
	/** The full text, as typed blocks in document order (ADR-0010). */
	body?: BodyBlock[];
	/** A line worth setting apart, drawn in a boxed pull quote. */
	pullQuote?: string;
	/** A photo or video still. Without `url` a labelled placeholder is drawn. */
	image?: ItemImage;
	/** Video length in minutes, for the `video` type. */
	durationMinutes?: number;
	reasons: Reason[];
}

/** The closed set of body block kinds the RSS plugin emits (ADR-0010 §1). */
export type BodyBlock =
	| { kind: 'paragraph'; text: string }
	| { kind: 'heading'; level: number; text: string }
	| { kind: 'image'; url: string; alt?: string }
	| { kind: 'list'; ordered: boolean; items: string[] }
	| { kind: 'quote'; text: string }
	| { kind: 'code'; text: string };

export interface ItemImage {
	url?: string;
	alt: string;
	caption?: string;
}

/** A source that did not answer, shown in its section (design: "Source notice"). */
export interface SourceNotice {
	sectionKey: string;
	source: string;
	/** ISO 8601 UTC of the last successful fetch, when known. */
	lastSuccessfulAt?: string;
}

export interface Edition {
	/** `profiles.name`, e.g. "flipersome's Daily Tea". */
	paperName: string;
	number: number;
	/** `YYYY-MM-DD` in the owner's timezone. */
	localDate: string;
	composedAt: string;
	/** IANA name from `users.timezone`; every time on the page is shown in it. */
	timezone: string;
	status: 'ready' | 'partial';
	layout: FrozenLayout;
	items: EditionItem[];
	/** Sources that were unavailable for this edition. */
	notices?: SourceNotice[];
}

export interface EditionLink {
	number: number;
	localDate: string;
}

/** What the page needs beyond the edition itself. */
export interface EditionPageData {
	slug: string;
	edition: Edition;
	previous: EditionLink | null;
	next: EditionLink | null;
	/** Every past edition, newest first, for the reader's sidebar. */
	editions: EditionLink[];
	/** True when the sidebar omits older editions. */
	hasMore: boolean;
	/** When the paper's next scheduled edition is made; null when unknown. */
	nextEdition?: NextEdition | null;
}

/** The next scheduled compose: a UTC instant and the paper's timezone. */
export interface NextEdition {
	at: string;
	timezone: string;
}
