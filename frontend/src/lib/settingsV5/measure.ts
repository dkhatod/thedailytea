import type { DeskDraft, Room } from './deskChoices';

export const ROOM_WEIGHT: Record<Room, number> = { less: 1, usual: 2, more: 3 };

export interface MeasureNode {
	id: string;
	name: string;
	room: Room;
	weight: number;
	share: number;
	children: MeasureNode[];
}

export interface MeasureHidden {
	id: string;
	name: string;
	room: Room;
	parent: string | null;
}

export interface RoomMeasure {
	total: number;
	shown: number;
	rooms: Record<Room, number>;
	segments: MeasureNode[];
	hiddenDesks: MeasureHidden[];
}

function branchWeight(id: string, visible: DeskDraft[], byParent: Map<string | null, DeskDraft[]>, seen: Set<string>): number {
	if (seen.has(id)) return 0;
	seen.add(id);
	const own = visible.find((row) => row.id === id);
	if (!own) return 0;
	let total = ROOM_WEIGHT[own.room];
	for (const child of byParent.get(id) ?? []) total += branchWeight(child.id, visible, byParent, seen);
	return total;
}

function nodeOf(desk: DeskDraft, visible: DeskDraft[], byParent: Map<string | null, DeskDraft[]>, total: number): MeasureNode {
	const weight = branchWeight(desk.id, visible, byParent, new Set());
	const children = (byParent.get(desk.id) ?? []).map((child) =>
		nodeOf(child, visible, byParent, total)
	);
	return {
		id: desk.id,
		name: desk.name,
		room: desk.room,
		weight,
		share: total > 0 ? weight / total : 0,
		children
	};
}

export function roomMeasure(drafts: readonly DeskDraft[]): RoomMeasure {
	const visible = drafts.filter((desk) => !desk.hidden);
	const hiddenDesks = drafts
		.filter((desk) => desk.hidden)
		.map((desk) => ({ id: desk.id, name: desk.name, room: desk.room, parent: desk.parent }));
	const rooms: Record<Room, number> = { less: 0, usual: 0, more: 0 };
	for (const desk of visible) rooms[desk.room] += 1;
	const byParent = new Map<string | null, DeskDraft[]>();
	for (const desk of visible) {
		const group = byParent.get(desk.parent) ?? [];
		group.push(desk);
		byParent.set(desk.parent, group);
	}
	const visibleIds = new Set(visible.map((desk) => desk.id));
	const roots = visible.filter((desk) => !desk.parent || !visibleIds.has(desk.parent));
	const scaled = roots.map((desk) => nodeOf(desk, visible, byParent, 1));
	const total = scaled.reduce((sum, node) => sum + node.weight, 0);
	const segments = scaled.map((node) => ({
		...node,
		share: total > 0 ? node.weight / total : 0,
		children: node.children.map((child) => ({
			...child,
			share: total > 0 ? child.weight / total : 0
		}))
	}));
	return { total, shown: visible.length, rooms, segments, hiddenDesks };
}

export function sectionOrders(drafts: readonly DeskDraft[]): Record<string, number> {
	return Object.fromEntries(drafts.map((desk, index) => [desk.id, index + 1]));
}
