/**
 * Groups and movement (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * A group is the unit the camera frames: one page, or two consecutive pages in
 * reading order. There is no even-count assumption — a 5-page paper is
 * `A1–A2`, `B1–C1`, `D1`, and a lone page is framed alone.
 */
import type { Box } from './camera';
import type { Direction } from './gestures';
import { spreadKeys, type ReaderGeom, type ReaderPos } from './readerModel';
import type { ReaderMode } from './settings';

export interface Group {
	/** Position in reading order. */
	index: number;
	/** The stored page keys, in reading order. */
	keys: string[];
}

/** Take 1 or 2 consecutive pages per group. Order in, order out. */
export function groupPages(order: string[], perGroup: 1 | 2): Group[] {
	const groups: Group[] = [];
	for (let i = 0; i < order.length; i += perGroup) {
		groups.push({ index: groups.length, keys: order.slice(i, i + perGroup) });
	}
	return groups;
}

/** The section letter of a page key: "B1" is "B", "AA12" is "AA". */
export function letterOf(page: string): string {
	const match = /^([A-Z]+)\d*$/.exec(page);
	return match ? match[1] : '';
}

/** Every section a group touches, in reading order. A spread names both. */
export function lettersOf(keys: string[]): string[] {
	const letters: string[] = [];
	for (const key of keys) {
		const letter = letterOf(key);
		if (letter && !letters.includes(letter)) letters.push(letter);
	}
	return letters;
}

/** The label the toolbar shows: "B1–C1" for a spread, "D1" for one page. */
export function groupLabel(keys: string[]): string {
	if (keys.length === 0) return '';
	if (keys.length === 1) return keys[0];
	return `${keys[0]}\u2013${keys[keys.length - 1]}`;
}

/** The minimum forward travel that counts as a real move in that direction. */
const FORWARD_THRESHOLD = 40;

/** How much being off-axis costs, relative to travelling forward. */
const OFF_AXIS_COST = 1.6;

/**
 * The neighbour in a direction, chosen by cost and not by distance.
 *
 * Distance alone picks a far diagonal over the page next door (the reported
 * bug: down from `A1–A2` went to `D1`, skipping `B1–C1`). Cost charges forward
 * travel plus 1.6x the sideways travel, so the nearest page in the direction the
 * reader pointed wins.
 */
export function neighbourIndex(
	boxes: Box[],
	from: number,
	dx: number,
	dy: number
): number | null {
	const origin = boxes[from];
	if (!origin || (dx === 0 && dy === 0)) return null;
	const originX = origin.x + origin.w / 2;
	const originY = origin.y + origin.h / 2;

	let best: number | null = null;
	let bestCost = Infinity;
	boxes.forEach((box, index) => {
		if (index === from) return;
		const deltaX = box.x + box.w / 2 - originX;
		const deltaY = box.y + box.h / 2 - originY;
		const along = dx * deltaX + dy * deltaY;
		const across = Math.abs(dx * deltaY - dy * deltaX);
		if (along <= FORWARD_THRESHOLD || across >= OFF_AXIS_COST * along) return;
		const cost = along + OFF_AXIS_COST * across;
		if (cost < bestCost) {
			bestCost = cost;
			best = index;
		}
	});
	return best;
}

/**
 * One move. The spatial neighbour if there is one; otherwise the next group in
 * reading order, so pressing right at the end of a section walks the paper
 * instead of dropping the reader onto the floor. Null means the paper ends here,
 * which the caller turns into the shelf (paper pace) or a stop (magazine).
 */
export function stepTarget(
	count: number,
	boxes: Box[],
	from: number,
	dx: number,
	dy: number
): number | null {
	const neighbour = neighbourIndex(boxes, from, dx, dy);
	if (neighbour !== null) return neighbour;
	const forward = dx + dy > 0;
	const candidate = from + (forward ? 1 : -1);
	return candidate >= 0 && candidate < count ? candidate : null;
}

/**
 * The label the edge hint announces for one more move. The magazine's next
 * rung can be the cover, which has no group of its own.
 */
export function nextLabel(
	dir: Direction,
	geom: ReaderGeom,
	view: ReaderPos,
	mode: ReaderMode
): string | null {
	if (mode === 'magazine') {
		const raw = (view.cover ? -1 : view.gi) + dir;
		const to = raw >= geom.desk.groups.length ? -1 : raw < -1 ? geom.desk.groups.length - 1 : raw;
		if (to === -1) return 'the cover';
		const keys = spreadKeys(geom, to);
		return keys.length > 0 ? groupLabel(keys) : null;
	}
	if (view.stop === 'shelf') {
		const group = geom.desk.groups[dir > 0 ? 0 : geom.desk.groups.length - 1];
		return group ? groupLabel(group.keys) : null;
	}
	const group = geom.desk.groups[view.gi + dir];
	return group ? groupLabel(group.keys) : null;
}
