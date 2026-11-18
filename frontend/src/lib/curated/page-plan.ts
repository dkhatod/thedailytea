/**
 * The page plan, as the reader sees it: the frozen display list the composer
 * measured (docs/curated-edition-implementation-plan.md §2.2, §2.10; the schema
 * is `backend/app/curated/contracts/page_plan.py`).
 *
 * The reader draws these values and measures nothing. This module holds the
 * shape, the frame lookup and the document order; it decides no geometry.
 */

export type PrimitiveType = 'text' | 'line' | 'picture' | 'rule' | 'marks' | 'rows';

export type PrimitiveRole =
	| 'masthead'
	| 'title'
	| 'credit'
	| 'deck'
	| 'heading'
	| 'body'
	| 'label'
	| 'note'
	| 'folio'
	| 'picture'
	| 'rule'
	| 'marks'
	| 'row';

export type PageRole = 'cover' | 'contents' | 'body' | 'back-cover';

/** One line, already broken by the composer, with its measured width. */
export interface TextLine {
	text: string;
	width_px: number;
}

/** One positioned thing on a page. */
export interface Primitive {
	type: PrimitiveType;
	x_px: number;
	y_px: number;
	w_px: number;
	h_px: number;
	role: PrimitiveRole;
	cut?: string | null;
	size_px?: number | null;
	line_px?: number | null;
	/** Set as capitals: the plan's words are already capitals, so the reader draws them as they are. */
	caps?: boolean;
	/** The gap drawn after each character, in px, already counted in every line's `width_px`. */
	tracking_px?: number | null;
	lines?: TextLine[];
	item_id?: string | null;
	/** The item whose picture this is: a furniture still names the feature it stands beside. */
	picture_item_id?: string | null;
	block_index?: number | null;
	line_index?: number | null;
	note_n?: number | null;
	group_id?: string | null;
	alt?: string | null;
	/** A picture's image url: the reader fits it inside the box the plan states. */
	src?: string | null;
	/** A video's still: the reader draws a play mark on its box. */
	play?: boolean;
	/** The words a picture carries over it: a still's length. */
	badge?: string | null;
	/** A marks part's counts: the filled marks, and how many it draws (page kit §5). */
	marks_filled?: number | null;
	marks_of?: number | null;
	/** Which palette slot this draws in (step 2, DK0373): a slot, never a hex. */
	tone?: Tone;
	/** Which edge of its box a text primitive stands against (the mockup's right column). */
	align?: 'left' | 'right';
}

/** The colour a primitive draws in, as a slot of the plan's palette (§2.10). */
export type Tone = 'ink' | 'chalk' | 'accent' | 'stock' | 'soft' | 'paper';

export interface Palette {
	stock: string;
	accent: string;
	paper: string;
	ink: string;
	chalk: string;
	soft: string;
}

export interface BlockRef {
	group_id: string;
	item_id: string;
	part: number;
	of_parts: number;
}

export interface FitCode {
	step: number;
	code: string;
	params: Record<string, unknown>;
}

/** A primitive's address in the plan, used to state the document order (§2.9). */
export interface PrimitiveRef {
	page_n: number;
	index: number;
}

export interface Page {
	n: number;
	role: PageRole;
	section?: string;
	stock?: boolean;
	slack_px: number;
	primitives: Primitive[];
	fit?: FitCode[];
	blocks?: BlockRef[];
	feats?: string[];
	rids?: string[];
	refs?: Record<string, number>;
	continued_from?: number | null;
	continued_on?: number | null;
	/** A page that may breathe: the cover and the lead opener (`check.mjs`'s data-air). */
	air?: boolean;
	/** A page that shows a rule's limit, named as a structured reason (§2.10). */
	finding?: { kind: string; code: string; params: Record<string, unknown> } | null;
}

export interface PagePlan {
	schema_version: string;
	edition_id: string;
	frame_id: string;
	palette: Palette;
	/**
	 * The colours print uses: white paper and black ink (page kit §6). The plan states
	 * them, so a printed sheet resolves no style and a screen reader's colours never
	 * reach the page.
	 */
	print_palette?: Palette;
	pages: Page[];
	reading_order?: PrimitiveRef[];
	/** The fit search's cost for the plan it kept, and the scale step (§2.3, §7.5 step 3). */
	badness?: number | null;
	scale_step?: number;
}

/** A frame's page box, at 96 dpi. Absent from the plan: the style owns it (§2.7). */
export interface Frame {
	width_px: number;
	height_px: number;
}

/**
 * Step 1 draws the A4 desktop frame only (page kit §2: 794 × 1123 px). A style
 * declares more frames at step 7; until the plan carries its own box, an
 * unknown id falls back to the extents the composer actually used.
 */
const FRAMES: Record<string, Frame> = {
	a4: { width_px: 794, height_px: 1123 },
	// The phone frame the style declares (paper.json). A plan that names a frame this
	// table does not know is measured from its own primitives, below.
	phone: { width_px: 390, height_px: 844 }
};

export function frameOf(plan: PagePlan): Frame {
	const known = FRAMES[plan.frame_id.toLowerCase()];
	if (known) return known;
	let width = 0;
	let height = 0;
	for (const page of plan.pages) {
		for (const p of page.primitives) {
			width = Math.max(width, p.x_px + p.w_px);
			height = Math.max(height, p.y_px + p.h_px);
		}
	}
	return { width_px: Math.ceil(width), height_px: Math.ceil(height) };
}

/**
 * A page's primitives in document order: the plan's `reading_order` when it
 * states one, and the composer's own order otherwise (it appends as it pours).
 */
export function orderedPrimitives(plan: PagePlan, page: Page): Primitive[] {
	const order = plan.reading_order ?? [];
	if (order.length === 0) return page.primitives;
	const rank = new Map<number, number>();
	for (const ref of order) {
		if (ref.page_n !== page.n) continue;
		rank.set(ref.index, rank.size);
	}
	return page.primitives
		.map((primitive, index) => ({ primitive, key: rank.get(index) ?? rank.size + index }))
		.sort((a, b) => a.key - b.key)
		.map((entry) => entry.primitive);
}

/** Every text line in the plan, in document order — what the parity rig measures. */
export function textLines(plan: PagePlan): Array<{
	page_n: number;
	role: PrimitiveRole;
	cut: string;
	size_px: number;
	line_px: number;
	text: string;
	width_px: number;
}> {
	const out = [];
	for (const page of plan.pages) {
		for (const primitive of orderedPrimitives(plan, page)) {
			if (primitive.type !== 'text') continue;
			for (const line of primitive.lines ?? []) {
				out.push({
					page_n: page.n,
					role: primitive.role,
					cut: primitive.cut ?? '',
					size_px: primitive.size_px ?? 0,
					line_px: primitive.line_px ?? 0,
					text: line.text,
					width_px: line.width_px
				});
			}
		}
	}
	return out;
}

/**
 * The colour a text primitive draws in: the palette slot the plan states, else the
 * one its role takes. `chalk` reads as ink because the page has already resolved
 * which ink reads on its ground (`textColourOn`); `soft` is the muted ink.
 */
export function textTone(primitive: Primitive): Tone {
	if (primitive.tone === 'soft') return 'soft';
	if (primitive.tone === 'accent') return 'accent';
	if (primitive.role === 'label' || primitive.role === 'note') return 'accent';
	return 'ink';
}

/**
 * A muted ink: the page's own readable colour at reduced strength, so it mutes on
 * paper and on the stock alike (the browser composites it over the page). A colour
 * this cannot read — a `color-mix`, a named colour — is left as it stands.
 */
export function mutedColour(hex: string, strength = 0.62): string {
	if (!/^#[0-9a-f]{6}$/i.test(hex)) return hex;
	const alpha = Math.round(Math.min(Math.max(strength, 0), 1) * 255);
	return `${hex}${alpha.toString(16).padStart(2, '0')}`;
}

/**
 * The colour text takes on a background. The page plan stores no colour per
 * primitive, so the reader picks: the paper's ink on a light ground, its chalk
 * on a dark one (page kit §6 — text on the stock must still read). A plan that
 * wanted a per-primitive colour would need a contract field, not a guess here.
 */
export function textColourOn(palette: Palette, background: string): string {
	const [r, g, b] = [1, 3, 5].map((at) => Number.parseInt(background.slice(at, at + 2), 16) / 255);
	const luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b;
	return luminance < 0.5 ? palette.chalk : palette.ink;
}

/** The element a heading role prints as (plan §2.9: a heading is a heading element). */
export function headingLevel(role: PrimitiveRole): 1 | 2 | 3 | null {
	if (role === 'masthead') return 1;
	if (role === 'title') return 2;
	if (role === 'heading') return 3;
	return null;
}
