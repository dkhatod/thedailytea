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

/**
 * Where the composer placed this item (docs/composer-design.md §5.1). Absent
 * on editions composed before schema 3, which the reader still flows.
 */
export interface Placement {
	/** The page as stored, e.g. "A1": the section letter and the page number. */
	page: string;
	/** A page row. 0 is the paper's top edge, so the masthead band counts. */
	row: number;
	/** 0-based column on the page grid. */
	col: number;
	colSpan: number;
	rowSpan: number;
	/** Rows of type; equal to `rowSpan` for text. */
	lines: number;
	blockKey: string | null;
	role: string | null;
	part: number | null;
	parts: number | null;
	/** Inclusive range of body blocks this row prints (ADR-0013 §11). */
	blockStart: number | null;
	blockEnd: number | null;
	continuesOnPage: string | null;
	continuedFromPage: string | null;
}

/** `editions.geometry`: the frozen page box, as the composer measured it. */
export interface PageGeometry {
	page: string;
	columns: number;
	gutterPx: number;
	widthPx: number;
	heightPx: number;
	contentWidthPx: number;
	contentHeightPx: number;
}

/** `editions.type_spec`: the frozen type, in px. */
export interface TypeSpec {
	family: string;
	weight: number;
	sizePx: number;
	leadingPx: number;
	columnPx: number;
}

/** The grid a page is drawn on: every number here is frozen on the edition. */
export interface PageBox {
	columns: number;
	gutter_px: number;
	content_width_px: number;
	content_height_px: number;
	size_px: number;
	row_px: number;
	/** Content height divided by the leading: how many rows a page holds. */
	rows: number;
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
	/** Where the composer put this item. Absent before schema 3 (see `Placement`). */
	placement?: Placement;
	/** The item version, which is what a margin mark is anchored to (ADR-0014). */
	itemVersionId?: string;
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

/**
 * Why items did not print (transparency, ARCHITECTURE §1). The composer stores a
 * cut row for each one, with a structured reason; these are the totals.
 */
export interface CutCounts {
	/** Fell outside the section's window, e.g. older than 7 days. */
	window: number;
	/** Already printed in an earlier edition. */
	seen: number;
	/** Every cut, including caps and duplicates. */
	total: number;
}

export interface Edition {
	/** Why items did not print, when the API reported any cuts. */
	cuts?: CutCounts;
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
	/** The page the edition was composed for. Absent before schema 3. */
	pageCount?: number;
	geometry?: PageGeometry;
	typeSpec?: TypeSpec;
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
}
