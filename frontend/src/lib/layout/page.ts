/**
 * The stored placement, read as a page (docs/composer-design.md §5.1, §11).
 *
 * Pure, no I/O: the browser draws where the composer said and computes nothing
 * about layout. Everything here is either a number frozen on the edition or a
 * lookup into it, so a page cannot disagree with the paper the server stored.
 *
 * Editions composed before schema 3 carry no placement. `placedPages` returns
 * an empty list for those and the reader falls back to the flow layout in
 * `plan.ts`, which is still the right page for them.
 */
import type { BodyBlock, Edition, EditionItem, PageBox, Placement } from './types';

/**
 * A4 at 96 dpi with 18/16/18/16 mm margins. Only used when an edition predates
 * the frozen box; every edition composed since schema 3 stores its own.
 */
const FALLBACK_BOX: PageBox = {
	columns: 12,
	gutter_px: 12,
	content_width_px: 674,
	content_height_px: 987,
	size_px: 17,
	row_px: 26,
	rows: 37
};

export interface PlacedItem {
	item: EditionItem;
	placement: Placement;
}

export interface DrawnPage {
	/** The page as stored, e.g. "A1". */
	key: string;
	/** The section the page belongs to, for the running head. */
	sectionKey: string;
	items: PlacedItem[];
	/** Rows at the top of this page reserved for the nameplate; 0 on inner pages. */
	mastheadRows: number;
	/** True when this page is the first page of its section. */
	sectionStart: boolean;
}

/**
 * Reading order of a page label: letters first (A..Z, then AA..), then number.
 * A label the composer cannot have written sorts last rather than throwing.
 */
export function pageOrder(page: string): number {
	const match = /^([A-Z]+)(\d+)$/.exec(page);
	if (!match) return Number.MAX_SAFE_INTEGER;
	let letters = 0;
	for (const ch of match[1]) letters = letters * 26 + (ch.charCodeAt(0) - 64);
	return letters * 10000 + Number(match[2]);
}

/** The pages of a placed edition, in reading order. Empty when unplaced. */
export function placedPages(edition: Edition): DrawnPage[] {
	const byPage = new Map<string, PlacedItem[]>();
	for (const item of edition.items) {
		const placement = item.placement;
		if (!placement || !placement.page) continue;
		const list = byPage.get(placement.page);
		if (list) list.push({ item, placement });
		else byPage.set(placement.page, [{ item, placement }]);
	}
	if (byPage.size === 0) return [];

	const keys = [...byPage.keys()].sort((a, b) => pageOrder(a) - pageOrder(b));
	let previousSection = '';
	return keys.map((key, index) => {
		// `key` came from this map, so the list exists; ?? [] says so without an
		// assertion that would break if the lookup ever changed.
		const items = (byPage.get(key) ?? []).sort(
			(a, b) => a.placement.row - b.placement.row || a.placement.col - b.placement.col
		);
		const sectionKey = items[0]?.item.sectionKey ?? '';
		const sectionStart = index === 0 || sectionKey !== previousSection;
		previousSection = sectionKey;
		// Everything above the first block on a page is furniture the composer
		// reserved: the nameplate on the paper's first page, the section band on
		// every section's first page. The renderer reads the height from the
		// placement, never from a constant, so the two cannot drift.
		const headRows = sectionStart ? Math.max(0, items[0]?.placement.row ?? 0) : 0;
		return {
			key,
			sectionKey,
			items,
			mastheadRows: index === 0 ? headRows : 0,
			sectionStart
		};
	});
}

/**
 * The grid to draw on, from the edition's frozen geometry and type spec.
 * Null when the edition has no placement, which is the caller's signal to use
 * the flow layout instead.
 */
export function pageBox(edition: Edition): PageBox | null {
	if (!edition.items.some((item) => item.placement)) return null;
	const geometry = edition.geometry;
	const spec = edition.typeSpec;
	const rowPx = spec?.leadingPx && spec.leadingPx > 0 ? spec.leadingPx : FALLBACK_BOX.row_px;
	const contentHeightPx = geometry?.contentHeightPx ?? FALLBACK_BOX.content_height_px;
	return {
		columns: geometry?.columns || FALLBACK_BOX.columns,
		gutter_px: geometry?.gutterPx ?? FALLBACK_BOX.gutter_px,
		content_width_px: geometry?.contentWidthPx ?? FALLBACK_BOX.content_width_px,
		content_height_px: contentHeightPx,
		size_px: spec?.sizePx ?? FALLBACK_BOX.size_px,
		row_px: rowPx,
		rows: Math.floor(contentHeightPx / rowPx)
	};
}

/**
 * One column of the page grid. The composer's `span_px` is
 * `(width + gutter) * span / columns - gutter`; equal CSS columns with that
 * gutter give exactly the same width, which is why the line counts the server
 * measured still hold in the browser.
 */
export function columnPx(box: PageBox): number {
	return (box.content_width_px - (box.columns - 1) * box.gutter_px) / box.columns;
}

/**
 * The item's cell on the page grid. CSS grid lines are 1-based, the stored
 * coordinates are 0-based.
 */
export function gridStyle(placement: Placement): string {
	return `grid-row: ${placement.row + 1} / span ${placement.rowSpan}; grid-column: ${
		placement.col + 1
	} / span ${placement.colSpan}`;
}

/**
 * The body blocks this row prints. A row with no stored range prints the whole
 * body: only a split carries a range (ADR-0013 §11). A range that runs past the
 * body prints nothing rather than the wrong paragraphs.
 */
export function partBlocks(item: EditionItem): BodyBlock[] {
	const body = item.body ?? [];
	const start = item.placement?.blockStart;
	if (start === null || start === undefined) return body;
	if (start >= body.length) return [];
	const end = item.placement?.blockEnd;
	return body.slice(start, end === null || end === undefined ? undefined : end + 1);
}

/** The title prints once, with the first part; a continuation does not repeat it. */
export function showsTitle(item: EditionItem): boolean {
	const part = item.placement?.part;
	return part === null || part === undefined || part <= 1;
}

/** The jump line, from the stored pointer, so it cannot disagree with the page. */
export function jumpLine(item: EditionItem): string | null {
	const continues = item.placement?.continuesOnPage;
	if (continues) return `Continued on page ${continues}`;
	const cameFrom = item.placement?.continuedFromPage;
	if (cameFrom) return `Continued from page ${cameFrom}`;
	return null;
}
