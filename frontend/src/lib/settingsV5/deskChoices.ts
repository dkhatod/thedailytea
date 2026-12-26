/**
 * A reader's section choices as one draft (ADR-0138).
 *
 * The API lists every style section in the style's order with the reader's room, whether it
 * prints, and its place. This module is the whole logic of the draft: what is changed, what is
 * written, how a section moves. It holds no UI so a test reads it without a browser.
 */
export const ROOMS = ['less', 'usual', 'more'] as const;
export type Room = (typeof ROOMS)[number];

export interface DeskApi {
	desk_id: string;
	name: string;
	room: string;
	hidden: boolean;
	position: number | null;
	parent?: string | null;
	default_hidden: boolean;
	stated: boolean;
	recent_sources?: string[];
	cloth?: string | null;
}

export interface DeskDraft {
	id: string;
	name: string;
	room: Room;
	hidden: boolean;
	defaultHidden: boolean;
	parent: string | null;
}

export interface DeskChoiceBody {
	desk_id: string;
	room: Room;
	hidden: boolean;
	position: number | null;
	name?: string | null;
	parent_desk_id?: string | null;
	cloth?: string | null;
}

const asRoom = (room: string): Room => (ROOMS as readonly string[]).includes(room) ? (room as Room) : 'usual';

/** The drafts in the order the paper prints: the reader's placed sections, then the style's. */
export function draftsFrom(api: readonly DeskApi[]): { drafts: DeskDraft[]; styleOrder: string[] } {
	const byId = new Map(api.map((row) => [row.desk_id, row]));
	const groups = new Map<string | null, DeskApi[]>();
	for (const row of api) {
		const parent = row.parent && byId.has(row.parent) && row.parent !== row.desk_id ? row.parent : null;
		const group = groups.get(parent) ?? [];
		group.push(row);
		groups.set(parent, group);
	}
	for (const group of groups.values()) group.sort((a, b) => (a.position ?? Infinity) - (b.position ?? Infinity));
	const ordered: DeskApi[] = [];
	const seen = new Set<string>();
	function append(row: DeskApi) {
		if (seen.has(row.desk_id)) return;
		seen.add(row.desk_id);
		ordered.push(row);
		for (const child of groups.get(row.desk_id) ?? []) append(child);
	}
	for (const row of groups.get(null) ?? []) append(row);
	for (const row of api) append(row);
	return {
		drafts: ordered.map((row) => ({
			id: row.desk_id, name: row.name, room: asRoom(row.room),
			hidden: row.hidden, defaultHidden: row.default_hidden, parent: row.parent ?? null
		})),
		styleOrder: api.map((row) => row.desk_id)
	};
}

/** The sections whose room, visibility or place differs from what is saved. */
export function changedDesks(now: readonly DeskDraft[], saved: readonly DeskDraft[]): Set<string> {
	const was = new Map(saved.map((row, index) => [row.id, { row, index }]));
	const changed = new Set<string>();
	now.forEach((row, index) => {
		const before = was.get(row.id);
		if (!before || before.row.room !== row.room || before.row.hidden !== row.hidden || before.index !== index) {
			changed.add(row.id);
		}
	});
	return changed;
}

/**
 * What is written: only a section the reader changed from the style's default, and a position for
 * every section only when the reader moved one. Everything else stays the style's, so a section
 * the style adds later still appears where the style puts it.
 */
export function payload(now: readonly DeskDraft[], styleOrder: readonly string[]): DeskChoiceBody[] {
	const moved = now.map((row) => row.id).join() !== styleOrder.join();
	const rows: DeskChoiceBody[] = [];
	now.forEach((row, index) => {
		if (row.room !== 'usual' || row.hidden !== row.defaultHidden || moved) {
			rows.push({ desk_id: row.id, room: row.room, hidden: row.hidden, position: moved ? index : null });
		}
	});
	return rows;
}

/** Move only among siblings; a section keeps its whole branch with it. */
export function canMove(list: readonly DeskDraft[], id: string, by: -1 | 1): boolean {
	const row = list.find((one) => one.id === id);
	if (!row) return false;
	const siblings = list.filter((one) => one.parent === row.parent);
	const index = siblings.findIndex((one) => one.id === id);
	return index + by >= 0 && index + by < siblings.length;
}

export function move(list: readonly DeskDraft[], id: string, by: -1 | 1): DeskDraft[] {
	if (!canMove(list, id, by)) return [...list];
	const row = list.find((one) => one.id === id)!;
	const siblings = list.filter((one) => one.parent === row.parent);
	const target = siblings[siblings.findIndex((one) => one.id === id) + by];
	const byId = new Map(list.map((one) => [one.id, one]));
	const inBranch = (one: DeskDraft, ancestor: string): boolean => {
		const visited = new Set<string>();
		let parent = one.parent;
		while (parent && !visited.has(parent)) {
			if (parent === ancestor) return true;
			visited.add(parent);
			parent = byId.get(parent)?.parent ?? null;
		}
		return false;
	};
	const branch = list.filter((one) => one.id === id || inBranch(one, id));
	const remaining = list.filter((one) => one.id !== id && !inBranch(one, id));
	let at = remaining.findIndex((one) => one.id === target.id);
	if (by === 1) {
		at++;
		while (at < remaining.length && inBranch(remaining[at], target.id)) at++;
	}
	remaining.splice(at, 0, ...branch);
	return remaining;
}

/** Collapse is a view-only outline choice; it never hides a section from the edition. */
export function outlineVisible(rows: readonly DeskDraft[], collapsed: ReadonlySet<string>): DeskDraft[] {
	const byId = new Map(rows.map((row) => [row.id, row]));
	return rows.filter((row) => {
		let parent = row.parent;
		const visited = new Set<string>();
		while (parent && !visited.has(parent)) {
			if (collapsed.has(parent)) return false;
			visited.add(parent);
			parent = byId.get(parent)?.parent ?? null;
		}
		return true;
	});
}
