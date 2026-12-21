/**
 * Geometry for the ink layer: rivers, label placement and small helpers.
 * Pure functions of their inputs, so a drawing is reproducible and testable.
 * Wobble is baked from ids, never random per frame.
 */
import { streamFor } from './hash';

export interface Pt { x: number; y: number }

export const f1 = (n: number) => Math.round(n * 10) / 10;
export const poly = (pts: Pt[], close = false) => pts.map((p, i) => `${i ? 'L' : 'M'}${f1(p.x)} ${f1(p.y)}`).join('') + (close ? 'Z' : '');

/** Catmull-Rom through the points, sampled roughly every `step` units. */
export function smooth(pts: Pt[], step = 4): Pt[] {
	if (pts.length < 3) return pts;
	const out: Pt[] = [];
	const P = [pts[0], ...pts, pts[pts.length - 1]];
	for (let i = 1; i < P.length - 2; i++) {
		const [p0, p1, p2, p3] = [P[i - 1], P[i], P[i + 1], P[i + 2]];
		const len = Math.hypot(p2.x - p1.x, p2.y - p1.y);
		const n = Math.max(2, Math.ceil(len / step));
		for (let k = 0; k < n; k++) {
			const t = k / n, t2 = t * t, t3 = t2 * t;
			out.push({
				x: 0.5 * (2 * p1.x + (-p0.x + p2.x) * t + (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 + (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3),
				y: 0.5 * (2 * p1.y + (-p0.y + p2.y) * t + (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 + (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3)
			});
		}
	}
	out.push(pts[pts.length - 1]);
	return out;
}

/** Order points into a walkable chain: start at one end of the main axis, go to the nearest unvisited. */
export function chain(pts: Pt[]): Pt[] {
	if (pts.length < 3) return pts;
	const cx = pts.reduce((s, p) => s + p.x, 0) / pts.length, cy = pts.reduce((s, p) => s + p.y, 0) / pts.length;
	let sxx = 0, sxy = 0, syy = 0;
	for (const p of pts) { sxx += (p.x - cx) ** 2; sxy += (p.x - cx) * (p.y - cy); syy += (p.y - cy) ** 2; }
	const th = 0.5 * Math.atan2(2 * sxy, sxx - syy);
	const ax = Math.cos(th), ay = Math.sin(th);
	const left = [...pts].sort((a, b) => (a.x - cx) * ax + (a.y - cy) * ay - ((b.x - cx) * ax + (b.y - cy) * ay));
	const todo = left.slice(1);
	const out = [left[0]];
	while (todo.length) {
		const last = out[out.length - 1];
		let bi = 0, bd = Infinity;
		todo.forEach((p, i) => { const d = Math.hypot(p.x - last.x, p.y - last.y); if (d < bd) { bd = d; bi = i; } });
		out.push(todo.splice(bi, 1)[0]);
	}
	return out;
}

export interface River { centre: Pt[]; ribbon: string; line: string; length: number }

/** A river through the sources of one thing: meandering, tapered at both ends. */
export function river(points: Pt[], id: string, pieces: number): River {
	const rnd = streamFor(id, 'river');
	const walk = chain(points);
	const ctrl: Pt[] = [];
	walk.forEach((p, i) => {
		ctrl.push(p);
		const q = walk[i + 1];
		if (!q) return;
		const dx = q.x - p.x, dy = q.y - p.y, len = Math.hypot(dx, dy) || 1;
		const nx = -dy / len, ny = dx / len;
		const k = Math.max(1, Math.floor(len / 70));
		for (let j = 1; j <= k; j++) {
			const t = j / (k + 1);
			const off = (rnd() - 0.5) * Math.min(26, len * 0.2) * 2;
			ctrl.push({ x: p.x + dx * t + nx * off, y: p.y + dy * t + ny * off });
		}
	});
	const centre = smooth(ctrl, 3.5);
	let length = 0;
	for (let i = 1; i < centre.length; i++) length += Math.hypot(centre[i].x - centre[i - 1].x, centre[i].y - centre[i - 1].y);
	const wmax = 1.7 + Math.log2(1 + pieces) * 0.38;
	const left: Pt[] = [], right: Pt[] = [];
	let run = 0;
	centre.forEach((p, i) => {
		const a = centre[Math.max(0, i - 1)], b = centre[Math.min(centre.length - 1, i + 1)];
		const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1;
		if (i) run += Math.hypot(p.x - centre[i - 1].x, p.y - centre[i - 1].y);
		const t = run / (length || 1);
		const w = wmax * (0.22 + 0.78 * Math.pow(Math.sin(Math.PI * Math.min(0.999, Math.max(0.001, t))), 0.55));
		const wob = 1 + 0.12 * Math.sin(run * 0.13 + rnd());
		left.push({ x: p.x - (dy / len) * w * wob, y: p.y + (dx / len) * w * wob });
		right.push({ x: p.x + (dy / len) * w * wob, y: p.y - (dx / len) * w * wob });
	});
	return { centre, ribbon: poly([...left, ...right.reverse()], true), line: poly(centre), length };
}

export interface Box { x: number; y: number; w: number; h: number }
export const hit = (a: Box, b: Box, pad = 0) => a.x < b.x + b.w + pad && a.x + a.w + pad > b.x && a.y < b.y + b.h + pad && a.y + a.h + pad > b.y;

export interface LabelIn { id: string; x: number; y: number; text: string; r: number; priority: number; sub?: string }
export interface LabelOut { id: string; x: number; y: number; anchor: 'start' | 'middle' | 'end'; box: Box }

/**
 * Place labels around their marks without overlap, in order of priority. A
 * label that cannot find clear paper is omitted; the mark itself is still
 * drawn, so nothing is hidden that has a record.
 * `width(text)` measures in the same units as the box.
 */
export function placeLabels(items: LabelIn[], width: (t: string) => number, height: number, taken: Box[] = []): LabelOut[] {
	const out: LabelOut[] = [];
	const boxes: Box[] = [...taken];
	const sorted = [...items].sort((a, b) => b.priority - a.priority || a.id.localeCompare(b.id));
	for (const it of sorted) {
		const w = Math.max(width(it.text), it.sub ? width(it.sub) : 0);
		const h = height * (it.sub ? 1.9 : 1);
		const g = it.r + 3;
		const cands: [number, number, 'start' | 'middle' | 'end'][] = [
			[it.x + g, it.y + height * 0.3, 'start'], [it.x - g, it.y + height * 0.3, 'end'],
			[it.x, it.y + g + height, 'middle'], [it.x, it.y - g - 2, 'middle'],
			[it.x + g * 0.8, it.y - g * 0.7, 'start'], [it.x - g * 0.8, it.y - g * 0.7, 'end'],
			[it.x + g * 0.8, it.y + g * 0.9 + height * 0.6, 'start'], [it.x - g * 0.8, it.y + g * 0.9 + height * 0.6, 'end']
		];
		for (const [x, y, anchor] of cands) {
			const bx = anchor === 'start' ? x : anchor === 'end' ? x - w : x - w / 2;
			const box = { x: bx, y: y - height * 0.85, w, h };
			if (boxes.some((b) => hit(b, box, 1.5))) continue;
			boxes.push(box);
			out.push({ id: it.id, x, y, anchor, box });
			break;
		}
	}
	return out;
}

/**
 * Choose where a shelf's name sits: over its own ground, on the clearest
 * paper, away from places and from other names. Returns the box centre.
 */
export function placeShelfName(c: Pt, spread: { w: number; h: number }, box: { w: number; h: number }, marks: Pt[], taken: Box[], land: (p: Pt) => number = () => 1): Pt & { cost: number } {
	let best = c, bestCost = Infinity;
	const gx = Math.max(70, spread.w * 0.5), gy = Math.max(60, spread.h * 0.55);
	for (let iy = -4; iy <= 4; iy++) {
		for (let ix = -4; ix <= 4; ix++) {
			const p = { x: c.x + (ix / 4) * gx, y: c.y + (iy / 4) * gy };
			const b = { x: p.x - box.w / 2, y: p.y - box.h / 2, w: box.w, h: box.h };
			let cost = Math.hypot(p.x - c.x, (p.y - c.y) * 1.3) * 0.12;
			for (const m of marks) {
				const dx = Math.max(b.x - m.x, 0, m.x - (b.x + b.w)), dy = Math.max(b.y - m.y, 0, m.y - (b.y + b.h));
				const d = Math.hypot(dx, dy);
				if (d < 30) cost += (30 - d) * 3;
			}
			for (const t of taken) if (hit(b, t, 6)) cost += 400;
			// Stay on land: every corner and the middle must be inside the coast.
			for (const q of [p, { x: b.x, y: b.y }, { x: b.x + b.w, y: b.y }, { x: b.x, y: b.y + b.h }, { x: b.x + b.w, y: b.y + b.h }]) if (land(q) < 0.8) cost += 140;
			if (cost < bestCost) { bestCost = cost; best = p; }
		}
	}
	return { ...best, cost: bestCost };
}
