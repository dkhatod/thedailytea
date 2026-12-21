/**
 * The land, as numbers.
 *
 * Each source casts a soft, finite bump of "territory" into its shelf's
 * channel. Territory is how many sources a shelf holds (a stable fact), so a
 * shelf's size never depends on how much printed lately. How strongly a place
 * is coloured, its "steeping", does: it is the share of the last 28 days a
 * source printed in. The renderer turns these grids into wash, rim and
 * contour lines; nothing here is drawn.
 */
import type { Evidence } from './types';
import type { Facts } from './terms';
import type { Layout } from './place';

export const MAX_CHANNELS = 12;
export const STEEP_DAYS = 28;
/** How long a new source takes to bloom from a point to its full reach, in days. */
export const BLOOM_DAYS = 24;
/** World units a source's territory reaches. */
export const REACH = 150;

const DAY = 86_400_000;
const t = (d: string) => Date.parse(`${d}T00:00:00Z`);
const easeOut = (x: number) => 1 - Math.pow(1 - Math.min(1, Math.max(0, x)), 3);

export interface FieldGrid {
	w: number;
	h: number;
	/** World rectangle the grid covers. */
	x0: number; y0: number; cell: number;
	/** MAX_CHANNELS shelf weights in groups of four (RGBA), each w*h*4 floats. */
	shelf: [Float32Array, Float32Array, Float32Array];
	/** R: weight-summed steeping, G: weight sum. */
	steep: Float32Array;
}

/** Counts of printed pieces per source in the 28 days up to and including `at`. */
export function steepingFor(e: Evidence, at: number): Record<string, number> {
	const from = at - STEEP_DAYS * DAY;
	const counts: Record<string, number> = {};
	for (const a of e.appearances) {
		const d = t(a.date);
		if (d <= at && d > from) counts[a.sourceId] = (counts[a.sourceId] ?? 0) + 1;
	}
	const out: Record<string, number> = {};
	for (const id of Object.keys(counts)) out[id] = 1 - Math.exp(-counts[id] / 3);
	return out;
}

export function newGrid(l: Layout, maxCells = 560): FieldGrid {
	const pad = REACH * 0.9;
	const x0 = l.bounds.x0 - pad, y0 = l.bounds.y0 - pad;
	const wW = l.bounds.x1 - l.bounds.x0 + pad * 2, hW = l.bounds.y1 - l.bounds.y0 + pad * 2;
	const cell = Math.max(4, Math.max(wW, hW) / maxCells);
	const w = Math.ceil(wW / cell), h = Math.ceil(hW / cell);
	const size = w * h * 4;
	return { w, h, x0, y0, cell, shelf: [new Float32Array(size), new Float32Array(size), new Float32Array(size)], steep: new Float32Array(size) };
}

/** Fill the grid for the paper as it stood on `at` (ms since epoch). Reuses the buffers. */
export function fillField(g: FieldGrid, e: Evidence, facts: Facts, l: Layout, at: number, steepingIn?: Record<string, number>): void {
	for (const a of g.shelf) a.fill(0);
	g.steep.fill(0);
	const steeping = steepingIn ?? steepingFor(e, at);
	const R = REACH / g.cell;
	for (const s of e.sources) {
		const f = facts.sources[s.id];
		const p = l.points[s.id];
		if (!f?.firstDate || !p) continue;
		const age = (at - t(f.firstDate)) / DAY;
		if (age < 0) continue;
		const bloom = 0.2 + 0.8 * easeOut(age / BLOOM_DAYS);
		const rr = R * (0.35 + 0.65 * bloom);
		const rr2 = rr * rr;
		const cx = (p.x - g.x0) / g.cell, cy = (p.y - g.y0) / g.cell;
		const ch = Math.min(p.shelf, MAX_CHANNELS - 1);
		const buf = g.shelf[ch >> 2], lane = ch & 3;
		const st = steeping[s.id] ?? 0;
		const x0 = Math.max(0, Math.floor(cx - rr)), x1 = Math.min(g.w - 1, Math.ceil(cx + rr));
		const y0 = Math.max(0, Math.floor(cy - rr)), y1 = Math.min(g.h - 1, Math.ceil(cy + rr));
		for (let y = y0; y <= y1; y++) {
			for (let x = x0; x <= x1; x++) {
				const dx = x - cx, dy = y - cy;
				const d2 = dx * dx + dy * dy;
				if (d2 >= rr2) continue;
				const q = 1 - d2 / rr2;
				const k = q * q * q * bloom;
				const i = (y * g.w + x) * 4;
				buf[i + lane] += k;
				g.steep[i] += k * st;
				g.steep[i + 1] += k;
			}
		}
	}
}

/** The territory density at a point, with the same kernel the grid uses. For label placement. */
export function landAt(sources: { x: number; y: number; age: number }[], x: number, y: number): number {
	let d = 0;
	for (const s of sources) {
		const bloom = 0.2 + 0.8 * easeOut(s.age / BLOOM_DAYS);
		const rr = REACH * (0.35 + 0.65 * bloom);
		const dx = x - s.x, dy = y - s.y;
		const d2 = dx * dx + dy * dy;
		if (d2 >= rr * rr) continue;
		const q = 1 - d2 / (rr * rr);
		d += q * q * q * bloom;
	}
	return d;
}
