/**
 * Where things sit, as a pure function of the evidence.
 *
 * Stability is the contract: a source's point depends only on its own id and
 * on sources that arrived EARLIER in the paper's printing. Adding a source can
 * never move one that is already drawn, so the chart is a place the reader
 * learns, not a layout that reshuffles. Shelf anchors work the same way.
 *
 * Distances are in "world units", a fixed physical spacing independent of how
 * many sources exist. The camera fits the result; a larger paper is a larger
 * world, not a re-packed one.
 */
import { hash32, streamFor } from './hash';
import type { Evidence } from './types';
import type { Facts } from './terms';

export const LAYOUT_VERSION = 1;

/** Minimum spacing between two sources, and how far apart neighbouring shelves sit. */
export const SPACING = 46;
export const ANCHOR_GAP = 215;
const UNFILED = '__unfiled';

export interface Point { x: number; y: number }
export interface PlacedShelf extends Point {
	id: string;
	name: string;
	hue: string;
	/** Channel index 0..n-1 in order of first arrival. */
	index: number;
	sourceIds: string[];
	unfiled: boolean;
}
export interface Layout {
	version: number;
	shelves: PlacedShelf[];
	points: Record<string, Point & { shelf: number }>;
	bounds: { x0: number; y0: number; x1: number; y1: number };
}

const dist = (a: Point, b: Point) => Math.hypot(a.x - b.x, a.y - b.y);

export function layout(e: Evidence, facts: Facts): Layout {
	const first = (id: string) => facts.sources[id]?.firstDate ?? '9999-12-31';
	const order = [...e.sources].sort((a, b) => (first(a.id) < first(b.id) ? -1 : first(a.id) > first(b.id) ? 1 : a.id.localeCompare(b.id)));

	// Shelves arrive in the order their first source printed; shelves with no print come last.
	const shelfOf = (s: (typeof e.sources)[number]) => s.shelfId ?? UNFILED;
	const shelfOrder: string[] = [];
	for (const s of order) if (!shelfOrder.includes(shelfOf(s))) shelfOrder.push(shelfOf(s));
	for (const sh of e.shelves) if (!shelfOrder.includes(sh.id)) shelfOrder.push(sh.id);

	// Anchors: each shelf attaches next to the existing continent at a gap, chosen from its own candidates.
	const anchors: PlacedShelf[] = [];
	shelfOrder.forEach((id, index) => {
		const meta = e.shelves.find((sh) => sh.id === id);
		const base = { id, index, name: meta?.name ?? 'Unfiled ground', hue: meta?.hue ?? 'slate', sourceIds: [] as string[], unfiled: id === UNFILED };
		if (index === 0) { anchors.push({ ...base, x: 0, y: 0 }); return; }
		const rnd = streamFor(id, 'anchor');
		let best: Point | null = null;
		let bestScore = Infinity;
		const cx = anchors.reduce((s, a) => s + a.x, 0) / anchors.length;
		const cy = anchors.reduce((s, a) => s + a.y, 0) / anchors.length;
		for (let c = 0; c < 64; c++) {
			const host = anchors[Math.floor(rnd() * anchors.length)];
			const ang = rnd() * Math.PI * 2;
			const gap = ANCHOR_GAP * (0.92 + rnd() * 0.3);
			const p = { x: host.x + Math.cos(ang) * gap, y: host.y + Math.sin(ang) * gap * 0.82 };
			const nearest = Math.min(...anchors.map((a) => dist(a, p)));
			if (nearest < ANCHOR_GAP * 0.86) continue;
			// Prefer to stay compact: close to the centroid, with the unfiled ground pushed to the edge.
			const pull = dist(p, { x: cx, y: cy });
			const score = id === UNFILED ? -pull : pull;
			if (score < bestScore) { bestScore = score; best = p; }
		}
		if (!best) {
			const ang = rnd() * Math.PI * 2;
			best = { x: cx + Math.cos(ang) * ANCHOR_GAP * 2, y: cy + Math.sin(ang) * ANCHOR_GAP * 2 };
		}
		anchors.push({ ...base, ...best });
	});
	const anchorById = new Map(anchors.map((a) => [a.id, a]));

	// Sources: in order of first printing, each takes the first acceptable candidate from its own stream.
	const points: Layout['points'] = {};
	const cellSize = SPACING;
	const bucket = new Map<string, Point[]>();
	const key = (x: number, y: number) => `${Math.floor(x / cellSize)},${Math.floor(y / cellSize)}`;
	const near = (p: Point) => {
		const cx = Math.floor(p.x / cellSize), cy = Math.floor(p.y / cellSize);
		for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (const q of bucket.get(`${cx + dx},${cy + dy}`) ?? []) if (dist(q, p) < SPACING) return true;
		return false;
	};
	// Only shelves that had arrived by now may influence this source, or a later shelf would move earlier sources.
	const arrived = new Set<string>();
	for (const s of order) {
		const shelf = anchorById.get(shelfOf(s))!;
		arrived.add(shelf.id);
		shelf.sourceIds.push(s.id);
		const rnd = streamFor(s.id, 'point');
		const slot = shelf.sourceIds.length - 1;
		let chosen: Point | null = null;
		for (let j = 0; j < 400 && !chosen; j++) {
			// A spiral of candidates that widens with the shelf's own population and with failed tries.
			const radius = SPACING * 0.55 * Math.sqrt(slot + 1 + j * 0.35) + rnd() * SPACING * 0.5;
			const ang = rnd() * Math.PI * 2;
			const p = { x: shelf.x + Math.cos(ang) * radius * 1.12, y: shelf.y + Math.sin(ang) * radius * 0.9 };
			if (near(p)) continue;
			// Stay on this shelf's side of its neighbours.
			const own = dist(p, shelf);
			if (anchors.some((a) => a !== shelf && arrived.has(a.id) && dist(p, a) < own * 0.85)) continue;
			chosen = p;
		}
		chosen ??= { x: shelf.x + (hash32(s.id) % 97) - 48, y: shelf.y + (hash32(`${s.id}y`) % 97) - 48 };
		(bucket.get(key(chosen.x, chosen.y)) ?? bucket.set(key(chosen.x, chosen.y), []).get(key(chosen.x, chosen.y))!).push(chosen);
		points[s.id] = { ...chosen, shelf: shelf.index };
	}

	// Anchors with no sources still get a place on the chart only if the shelf exists; keep them for names.
	const xs = Object.values(points).map((p) => p.x);
	const ys = Object.values(points).map((p) => p.y);
	const pad = 120;
	const bounds = xs.length
		? { x0: Math.min(...xs) - pad, y0: Math.min(...ys) - pad, x1: Math.max(...xs) + pad, y1: Math.max(...ys) + pad }
		: { x0: -400, y0: -250, x1: 400, y1: 250 };
	return { version: LAYOUT_VERSION, shelves: anchors, points, bounds };
}
