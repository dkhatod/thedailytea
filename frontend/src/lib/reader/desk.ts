/**
 * Where the sheets sit on the desk (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * The reader has one coordinate space: sheets are laid in reading order across a
 * two-column desk, and every camera fit is the box of the sheets it frames. Pure,
 * so the arrows and the fits are testable without a browser.
 */
import type { Box } from './camera';
import { groupPages, type Group } from './groups';

export interface SheetBox extends Box {
	/** The stored page key, e.g. "B1". */
	key: string;
}

export interface Desk {
	sheets: SheetBox[];
	groups: Group[];
	/** One box per group, in the same order: what the camera frames. */
	groupBoxes: Box[];
	/** The box of every sheet, for the shelf fit. */
	bounds: Box;
}

export interface DeskOptions {
	/** Sheets per row. Two, like a paper folded on a table. */
	columns?: number;
	/** Space between sheets, in px. Ignored when pairs are joined. */
	gap?: number;
	/**
	 * Join the two pages of a group with no gap, so a magazine spread is one
	 * object with a fold rather than two sheets on a desk.
	 */
	joinPairs?: boolean;
}

export function deskLayout(
	pageKeys: string[],
	page: { w: number; h: number },
	perGroup: 1 | 2,
	options: DeskOptions = {}
): Desk {
	const columns = Math.max(1, options.columns ?? 2);
	const gap = options.joinPairs ? 0 : (options.gap ?? 64);
	const stepX = page.w + gap;
	const stepY = page.h + gap;

	const sheets: SheetBox[] = pageKeys.map((key, index) => ({
		key,
		x: (index % columns) * stepX,
		y: Math.floor(index / columns) * stepY,
		w: page.w,
		h: page.h
	}));

	const groups = groupPages(pageKeys, perGroup);
	const groupBoxes = groups.map((group) => {
		const members = group.keys
			.map((key) => sheets.find((sheet) => sheet.key === key))
			.filter((sheet): sheet is SheetBox => sheet !== undefined);
		return members.length > 0 ? union(members) : { x: 0, y: 0, w: page.w, h: page.h };
	});

	const bounds = sheets.length > 0 ? union(sheets) : { x: 0, y: 0, w: page.w, h: page.h };
	return { sheets, groups, groupBoxes, bounds };
}

function union(boxes: Box[]): Box {
	const x = Math.min(...boxes.map((b) => b.x));
	const y = Math.min(...boxes.map((b) => b.y));
	const right = Math.max(...boxes.map((b) => b.x + b.w));
	const bottom = Math.max(...boxes.map((b) => b.y + b.h));
	return { x, y, w: right - x, h: bottom - y };
}
