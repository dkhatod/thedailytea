/**
 * The preparing scene's math (concept: harness-local theme-lab-v2).
 *
 * Pure: the room, the pour, the ribbon. The component owns the animation and
 * the phase, this owns the rules. Two rules must never be reimplemented:
 *
 * - **Paper stays paper.** The hour changes the *room* (desk, lamp, shadow);
 *   the sheet keeps its paper colour so the scene reads the same at 07:00 and
 *   23:00.
 * - **The pour eases toward the truth.** The level approaches the fraction of
 *   stories built; it never jumps and never overfills.
 */

export type HourTheme = 'morning' | 'day' | 'evening' | 'night';

export interface RoomPalette {
	desk: string;
	paper: string;
	/** [r, g, b, alpha] of the lamp's radial light. */
	lamp: [number, number, number, number];
	/** CSS position of the lamp's origin. */
	pos: string;
	/** Sheet shadow strength, 0..1. */
	sh: number;
	/** Warm halo under the sheet, 0..1. */
	halo: number;
}

export const ROOM: Record<HourTheme, RoomPalette> = {
	morning: { desk: '#E9DFCB', paper: '#FFFEFA', lamp: [255, 206, 138, 0.55], pos: '12% -6%', sh: 0.16, halo: 0 },
	day: { desk: '#E4DED0', paper: '#FFFFFF', lamp: [255, 255, 255, 0.7], pos: '50% -10%', sh: 0.16, halo: 0 },
	evening: { desk: '#5B402C', paper: '#FCF4E6', lamp: [255, 160, 90, 0.38], pos: '82% 34%', sh: 0.4, halo: 0.08 },
	night: { desk: '#14110F', paper: '#F9F2E7', lamp: [255, 186, 110, 0.22], pos: '50% 56%', sh: 0.55, halo: 0.18 }
};

/** The tea shifts with the hour; the paper does not. */
export const TEA: Record<HourTheme, [string, string]> = {
	morning: ['#D0953F', '#A9743A'],
	day: ['#B87A3A', '#8E5F2E'],
	evening: ['#C2762D', '#8A4E1E'],
	night: ['#C97A3F', '#8E4F22']
};

/** [boundary minutes, from, to]: the room blends across twenty minutes either side. */
const CUTS: Array<[number, HourTheme, HourTheme]> = [
	[300, 'night', 'morning'],
	[600, 'morning', 'day'],
	[1020, 'day', 'evening'],
	[1200, 'evening', 'night']
];

export function themeFor(min: number): HourTheme {
	if (min < 300) return 'night';
	if (min < 600) return 'morning';
	if (min < 1020) return 'day';
	if (min < 1200) return 'evening';
	return 'night';
}

export function lerp(a: number, b: number, f: number): number {
	return a + (b - a) * f;
}

/** Smoothstep: the blend's easing. */
export function sm(t: number): number {
	const x = Math.max(0, Math.min(1, t));
	return x * x * (3 - 2 * x);
}

function h2r(hex: string): [number, number, number] {
	return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16)) as [number, number, number];
}

export function mixHex(a: string, b: string, f: number): string {
	if (f <= 0) return a;
	if (f >= 1) return b;
	const ra = h2r(a);
	const rb = h2r(b);
	return (
		'#' +
		ra.map((v, i) =>
			Math.round(lerp(v, rb[i], f))
				.toString(16)
				.padStart(2, '0')
		).join('')
	);
}

function mixNums(a: number[], b: number[], f: number): number[] {
	return a.map((v, i) => lerp(v, b[i], f));
}

/**
 * The room at `minutes` past midnight: the fixed palette of the hour, blended
 * across each cutover so a 05:50 reader sees night easing into morning.
 */
export function roomAt(min: number): RoomPalette {
	const t = themeFor(min);
	const A = ROOM[t];
	for (const [bound, from, to] of CUTS) {
		if (Math.abs(min - bound) <= 10) {
			// `fTo` runs 0 (the `from` side) to 1 (the `to` side); this hour's
			// palette is A, so mix toward the other side by the distance from it.
			const fTo = sm((min - (bound - 10)) / 20);
			const onFromSide = t === from;
			const B = ROOM[onFromSide ? to : from];
			const f = onFromSide ? fTo : 1 - fTo;
			return {
				desk: mixHex(A.desk, B.desk, f),
				paper: mixHex(A.paper, B.paper, f),
				lamp: mixNums(A.lamp, B.lamp, f) as RoomPalette['lamp'],
				pos: f < 0.5 ? A.pos : B.pos,
				sh: lerp(A.sh, B.sh, f),
				halo: lerp(A.halo, B.halo, f)
			};
		}
	}
	return A;
}

// ---- the pour (world coordinates of the scene's 480x640 viewBox) -------------

/**
 * The composition, in the sheet's own units (480 wide, 640 tall): the kettle
 * cropped by the top-left corner, the cup from y=328 to 440, its saucer at 454,
 * and the scene's caption under it. The cup stops high enough that the caption
 * — whose text has a pixel floor for small screens — never collides with it.
 */
export const CX = 300;
/** The cup's rim, its floor, and the first filled row. */
export const RIM = 328;
export const BOT = 440;
export const TOP_FILL = 352;
/** Half-width of the cup at rim and floor, and the rim ellipse's vertical radius. */
export const HW_TOP = 68;
export const HW_BOT = 34;
export const RY = 8;

/**
 * Spout mouth: the kettle's transform is
 * `translate(106.8,94.8) rotate(17) scale(1.35)` and this is where that puts the
 * spout's tip. The kettle breaks the sheet's top-left corner on purpose — a
 * printed illustration cropped by the page, not a sticker centred on it.
 */
export const X1 = 291;
export const Y1 = 120;
/** Where the stream lands on the tea. */
export const X2 = 300;

/** The cup's silhouette, closed: one path for the outline and for its clip. */
export function cupBody(): string {
	const r = BOT - RIM;
	const p1 = RIM + 0.42 * r;
	const p2 = RIM + 0.78 * r;
	const p3 = RIM + 0.88 * r;
	const l = CX - HW_TOP;
	const rt = CX + HW_TOP;
	const bl = CX - HW_BOT;
	const br = CX + HW_BOT;
	return (
		`M${l} ${RIM}` +
		`C${l + 2} ${p1} ${l + 8} ${p2} ${l + 16} ${p3}` +
		`C${l + 20} ${p3 + 8} ${bl - 8} ${BOT} ${bl} ${BOT}` +
		`L${br} ${BOT}` +
		`C${br + 8} ${BOT} ${rt - 20} ${p3 + 8} ${rt - 16} ${p3}` +
		`C${rt - 8} ${p2} ${rt - 2} ${p1} ${rt} ${RIM}` +
		'Z'
	);
}

/**
 * The same silhouette without its mouth: an open path from one rim to the other,
 * down around the floor. Stroked after the tea, it is the cup's ink outline and
 * it hides the stream behind the front lip.
 */
export function cupSides(): string {
	const body = cupBody();
	// `cupBody` opens at the left rim and closes with the straight mouth line:
	// dropping only the `Z` leaves the sides and the floor.
	return body.slice(0, -1);
}

/** The rim's far edge (`front: false`) or its near lip. */
export function cupRim(front: boolean): string {
	return `M${CX - HW_TOP} ${RIM}A${HW_TOP} ${RY} 0 0 ${front ? 0 : 1} ${CX + HW_TOP} ${RIM}`;
}

/** The ear on the cup's right side. */
export function cupHandle(): string {
	const x = CX + HW_TOP;
	return `M${x} ${RIM + 20}C${x + 34} ${RIM + 22} ${x + 38} ${RIM + 56} ${x + 2} ${RIM + 62}`;
}

/** The tea surface for a fill fraction 0..1. */
export function surfY(p: number): number {
	const x = Math.max(0, Math.min(1, p));
	return BOT - (BOT - TOP_FILL) * x;
}

/** The cup tapers: its half-width at a surface height. */
export function halfW(y: number): number {
	const t = Math.max(0, Math.min(1, (y - RIM) / (BOT - RIM)));
	return HW_TOP - (HW_TOP - HW_BOT) * t;
}

/** Catmull-Rom through the sampled points, as a cubic Bezier path. */
function cr(p: Array<[number, number]>): string {
	let d = '';
	for (let i = 0; i < p.length - 1; i++) {
		const a = p[i - 1] || p[i];
		const b = p[i];
		const c = p[i + 1];
		const e = p[i + 2] || c;
		d += `C${(b[0] + (c[0] - a[0]) / 6).toFixed(1)},${(b[1] + (c[1] - a[1]) / 6).toFixed(1)} ${(c[0] - (e[0] - b[0]) / 6).toFixed(1)},${(c[1] - (e[1] - b[1]) / 6).toFixed(1)} ${c[0].toFixed(1)},${c[1].toFixed(1)}`;
	}
	return d;
}

/**
 * The stream: it leaves the spout on a gravity arc (x runs on the square root
 * of the fall), thins as it speeds up, wobbles with travelling waves, and
 * flares where it meets the tea. `wf` tapers the whole ribbon to nothing at
 * the end of the pour; `pulse` widens it when a story lands.
 */
export function ribbon(
	sy: number,
	t: number,
	wf: number,
	pulse: number,
	wobble = 1
): { d: string; h: string } {
	const N = 28;
	const L: Array<[number, number]> = [];
	const R: Array<[number, number]> = [];
	const C: Array<[number, number]> = [];
	const q = wobble ? 1 : 0;
	for (let i = 0; i <= N; i++) {
		const s = i / N;
		const y = Y1 + (sy - Y1) * s;
		const x = X1 + (X2 - X1) * Math.sqrt(s) + q * (Math.sin(s * 9 - t * 5) * 1.1 + Math.sin(s * 17 - t * 8.5) * 0.5) * s;
		const base = lerp(7.4, 3.4, Math.pow(s, 0.55));
		const w = (base * (1 + q * 0.07 * Math.sin(s * 12 - t * 6)) * (1 + 0.9 * sm((s - 0.93) / 0.07)) + pulse * 3.4 * (1 - s)) * (wf / 2);
		L.push([x - w, y]);
		R.push([x + w, y]);
		C.push([x - w * 0.35, y]);
	}
	return {
		d: `M${L[0][0].toFixed(1)},${L[0][1]}${cr(L)}L${R[N][0].toFixed(1)},${R[N][1].toFixed(1)}${cr(R.slice().reverse())}Z`,
		h: `M${C[0][0].toFixed(1)},${C[0][1]}${cr(C)}`
	};
}

/**
 * The pour's level, one frame. Eases toward `target` (the truth) with a rate
 * per second; a story's `pulse` widens the stream briefly. `dt` is clamped so
 * a backgrounded tab resumes without jumping the whole way.
 */
export function pourStep(
	level: number,
	target: number,
	dt: number,
	pulse: number,
	rate = 5
): { level: number; pulse: number } {
	const d = Math.min(0.05, Math.max(0, dt));
	const next = level + (target - level) * (1 - Math.exp(-d * rate));
	return { level: next, pulse: Math.max(0, pulse - d * 3.2) };
}
