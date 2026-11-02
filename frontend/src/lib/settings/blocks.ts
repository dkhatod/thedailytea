/**
 * The blocks a drawn page shows, as the boxes a reader can point at
 * (ADR-0043; TASK-DK0104).
 *
 * The drawing is the handle: a block on the preview is what the reader selects
 * to edit its look and width. That needs each printed block's rectangle on the
 * page grid, in the composer's own rows and columns — not a second arrangement.
 * Every number here comes from a frozen placement, so the box cannot disagree
 * with what is drawn under it (RULE-006).
 *
 * A block that continues onto the next page is one block in the layout and two
 * boxes in the drawing, which is why the caller passes one page at a time.
 */
import type { DrawnPage } from '../layout/page';

export interface BlockRect {
	/** The layout section this block belongs to. */
	sectionKey: string;
	/** The layout block, or null on an edition that placed no block key. */
	blockKey: string | null;
	/** Top-left corner on the page grid: 0-based row and column. */
	row: number;
	col: number;
	rowSpan: number;
	colSpan: number;
	/** How many printed entries this block drew on this page. */
	count: number;
	/** The page key, e.g. "A2". */
	page: string;
}

/** The identity a selection is remembered by: a section and its block. */
export function blockId(rect: Pick<BlockRect, 'sectionKey' | 'blockKey'>): string {
	return `${rect.sectionKey}:${rect.blockKey ?? ''}`;
}

/**
 * One box per block on a page: the union of its entries' placements.
 *
 * A block's entries need not be contiguous — a row look flows, a panel tiles —
 * so the box is the bounding rectangle, which is what a pointer can hit. A
 * placement with no block key groups by section, so an older edition still
 * selects something.
 */
export function blockRects(page: DrawnPage): BlockRect[] {
	const boxes = new Map<string, BlockRect>();
	for (const { item, placement } of page.items) {
		const sectionKey = placement.sectionKey ?? item.sectionKey;
		const blockKey = placement.blockKey ?? null;
		const id = `${sectionKey}:${blockKey ?? ''}`;
		const top = placement.row;
		const bottom = placement.row + placement.rowSpan;
		const left = placement.col;
		const right = placement.col + placement.colSpan;
		const box = boxes.get(id);
		if (!box) {
			boxes.set(id, {
				sectionKey,
				blockKey,
				row: top,
				col: left,
				rowSpan: placement.rowSpan,
				colSpan: placement.colSpan,
				count: 1,
				page: page.key
			});
			continue;
		}
		const row = Math.min(box.row, top);
		const col = Math.min(box.col, left);
		box.rowSpan = Math.max(box.row + box.rowSpan, bottom) - row;
		box.colSpan = Math.max(box.col + box.colSpan, right) - col;
		box.row = row;
		box.col = col;
		box.count += 1;
	}
	// Reading order: down the page, then across. A map keeps insertion order,
	// and the composer's placements arrive sorted, but a union can move a box
	// above the entry that created it.
	return [...boxes.values()].sort((a, b) => a.row - b.row || a.col - b.col);
}

/** The CSS grid line for a box in the sheet's grid, in the sheet's own words. */
export function rectStyle(rect: BlockRect): string {
	return `grid-row: ${rect.row + 1} / span ${rect.rowSpan}; grid-column: ${
		rect.col + 1
	} / span ${rect.colSpan}`;
}
