/**
 * The login scene's light engine, ported from docs/mockups/login-final.html
 * (locked final: rose hue, 100% warmness, 85% lamp strength, rect shape,
 * 0.5 falloff, 100% sun strength, clean edge).
 *
 * The pure half (keyframes, interpolation, static styles) is unit-tested in
 * light.test.ts and SSR-safe. startLightEngine touches the DOM and WebGL and
 * is only called from a client $effect.
 */
import { FRAG, VERT } from './shaders';

/** Locked tuning, straight from the mockup. */
export const SUN_STR = 1.0;
export const LAMP_STR = 0.85;
export const FALLOFF = 0.5;
/** 1 = rect: card-aligned box glow. */
export const SHAPE = 1;
/** Rose at 100% warmness. */
export const LAMP_COLOR = [1.0, 0.68, 0.55] as const;
/**
 * The light canvases render at half CSS resolution and get upscaled. The light
 * is smooth gradients, so the upscale is invisible and the fill rate drops 4x.
 */
export const LIGHT_SCALE = 0.5;

/**
 * 24h keyframes: [hour, dark, amb(rgb — the sky colour that multiplies onto
 * the paper), sunPos(x,y — y up), sunCol(rgb), sun, blinds, lamp].
 */
export type Keyframe = [
	number,
	number,
	[number, number, number],
	[number, number],
	[number, number, number],
	number,
	number,
	number
];

export const KEYFRAMES: Keyframe[] = [
	[0.0, 1.05, [0.16, 0.18, 0.3], [0.0, 0.0], [1.0, 1.0, 1.0], 0.0, 0.0, 1.0],
	[4.5, 1.05, [0.18, 0.19, 0.32], [0.0, 0.0], [1.0, 1.0, 1.0], 0.0, 0.0, 0.95],
	[7.0, 0.38, [0.74, 0.62, 0.78], [-0.85, 0.45], [1.0, 0.85, 0.72], 0.45, 0.3, 0.3],
	[9.5, 0.14, [0.93, 0.94, 1.0], [-0.75, 0.55], [1.0, 0.92, 0.78], 0.8, 0.9, 0.1],
	[12.5, 0.02, [0.98, 0.99, 1.0], [0.0, 1.0], [1.0, 1.0, 1.0], 0.22, 0.0, 0.0],
	[15.0, 0.02, [0.98, 0.99, 1.0], [0.0, 1.0], [1.0, 1.0, 1.0], 0.22, 0.0, 0.0],
	[17.5, 0.18, [0.92, 0.79, 0.68], [0.8, 0.5], [1.0, 0.82, 0.62], 0.65, 0.7, 0.1],
	[20.0, 0.72, [0.42, 0.3, 0.44], [0.9, 0.75], [1.0, 0.62, 0.45], 0.18, 0.15, 0.6],
	[22.0, 1.05, [0.16, 0.18, 0.3], [0.0, 0.0], [1.0, 1.0, 1.0], 0.0, 0.0, 1.0],
	[24.0, 1.05, [0.16, 0.18, 0.3], [0.0, 0.0], [1.0, 1.0, 1.0], 0.0, 0.0, 1.0]
];

/**
 * The 12 shader channels at local hour h:
 * [dark, amb(3), sunPos(2), sunCol(3), sun, blinds, lamp].
 * Channels ease between keyframes with smoothstep, so the sky never snaps.
 */
export function sampleKF(h: number): number[] {
	const hour = Math.min(24, Math.max(0, h));
	let a = KEYFRAMES[0];
	let b = KEYFRAMES[1];
	for (let i = 0; i < KEYFRAMES.length - 1; i += 1) {
		if (hour >= KEYFRAMES[i][0] && hour <= KEYFRAMES[i + 1][0]) {
			a = KEYFRAMES[i];
			b = KEYFRAMES[i + 1];
			break;
		}
	}
	const t = (hour - a[0]) / Math.max(1e-6, b[0] - a[0]);
	const s = t * t * (3 - 2 * t);
	const L = (x: number, y: number) => x + (y - x) * s;
	return [
		L(a[1], b[1]),
		L(a[2][0], b[2][0]),
		L(a[2][1], b[2][1]),
		L(a[2][2], b[2][2]),
		L(a[3][0], b[3][0]),
		L(a[3][1], b[3][1]),
		L(a[4][0], b[4][0]),
		L(a[4][1], b[4][1]),
		L(a[4][2], b[4][2]),
		L(a[5], b[5]),
		L(a[6], b[6]),
		L(a[7], b[7])
	];
}

/** The 15 uniforms the frame loop tweens toward: sampleKF plus the lamp colour. */
export function targets(hour: number): number[] {
	const s = sampleKF(hour);
	return [
		Math.min(1, s[0]),
		s[1],
		s[2],
		s[3],
		s[4],
		s[5],
		s[6],
		s[7],
		s[8],
		s[9],
		s[10],
		s[11],
		LAMP_COLOR[0],
		LAMP_COLOR[1],
		LAMP_COLOR[2]
	];
}

/** Red-pen strikes the masthead through the night. */
export function isNight(hour: number): boolean {
	return hour < 5.5 || hour >= 19.5;
}

/* ---- Static sheet styling (the mockup's `apply()`), computed once. ---- */

/**
 * Lit bump map. The slope/intercept pair re-centres flat paper on pure white,
 * so multiply only adds tooth, never greys the sheet.
 */
function bump(f: number, s: number, az: number, el: number, g: number): string {
	const k = (1 - g * Math.sin((el * Math.PI) / 180)).toFixed(3);
	const fn = (c: string) => `<feFunc${c} type='linear' slope='${g}' intercept='${k}'/>`;
	const svg = `<svg xmlns='http://www.w3.org/2000/svg' width='520' height='560'><filter id='b' x='0' y='0' width='100%' height='100%'><feTurbulence type='fractalNoise' baseFrequency='${f}' numOctaves='5' seed='3' result='t'/><feDiffuseLighting in='t' lighting-color='#fff' surfaceScale='${s}' result='l'><feDistantLight azimuth='${az}' elevation='${el}'/></feDiffuseLighting><feComponentTransfer in='l'>${fn('R')}${fn('G')}${fn('B')}</feComponentTransfer></filter><rect width='100%' height='100%' filter='url(#b)'/></svg>`;
	return `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;
}

/** Clean edge, baked: 2px radius, lit fibre bump map, white-toned sheet. */
export const STAGE_VARS: Record<string, string> = {
	'--fibers': bump(0.04, 2, 75, 45, 2.1),
	'--grain-o': '.3',
	'--sheet-shadow': '0 1px 2px rgba(60,45,30,.22), 0 10px 18px rgba(60,45,30,.10), 0 30px 52px rgba(60,45,30,.13)',
	'--card-bg': 'linear-gradient(172deg,#FFFFFF,#FCFCFA)',
	'--edge-filter': 'none',
	'--grain-inset': '0px',
	'--radius': '2px'
};

/** STAGE_VARS as one `style` attribute value. */
export const STAGE_STYLE = Object.entries(STAGE_VARS)
	.map(([k, v]) => `${k}: ${v}`)
	.join('; ');

/* ---- The client engine. ---- */

interface GLProgram {
	gl: WebGLRenderingContext;
	prog: WebGLProgram;
	u: Record<string, WebGLUniformLocation | null>;
}

function initGL(canvas: HTMLCanvasElement): GLProgram | null {
	const gl = canvas.getContext('webgl', { antialias: false });
	if (!gl) return null;
	const mk = (type: number): WebGLShader | null => {
		const sh = gl.createShader(type);
		if (!sh) return null;
		gl.shaderSource(sh, type === gl.VERTEX_SHADER ? VERT : FRAG);
		gl.compileShader(sh);
		if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
			console.error(gl.getShaderInfoLog(sh));
			return null;
		}
		return sh;
	};
	const vs = mk(gl.VERTEX_SHADER);
	const fs = mk(gl.FRAGMENT_SHADER);
	if (!vs || !fs) return null;
	const prog = gl.createProgram();
	gl.attachShader(prog, vs);
	gl.attachShader(prog, fs);
	gl.linkProgram(prog);
	if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
		console.error(gl.getProgramInfoLog(prog));
		return null;
	}
	const buf = gl.createBuffer();
	gl.bindBuffer(gl.ARRAY_BUFFER, buf);
	gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
	gl.enableVertexAttribArray(0);
	gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
	const u: Record<string, WebGLUniformLocation | null> = {};
	for (const n of [
		'res',
		'pass',
		'dark',
		'amb',
		'sunPos',
		'sunCol',
		'sun',
		'blinds',
		'sunStr',
		'cardC',
		'cardHalf',
		'cardR',
		'lamp',
		'lampCol',
		'lampStr',
		'shape',
		'lampPos',
		'falloff'
	]) {
		u[n] = gl.getUniformLocation(prog, 'u_' + n);
	}
	return { gl, prog, u };
}

export interface LightEngineOptions {
	shade: HTMLCanvasElement;
	glow: HTMLCanvasElement;
	/** The sheet stack; the front card is located inside it. */
	stack: HTMLElement;
	/** Called when the night threshold is crossed. */
	onNight?: (night: boolean) => void;
}

/**
 * Runs the day/night light loop over the two blend canvases. Returns a
 * dispose function that cancels the frame loop and resize listener.
 * No-op (and cheap) when WebGL is unavailable: the scene is still fully
 * usable, just unlit.
 */
export function startLightEngine(opts: LightEngineOptions): () => void {
	const { shade, glow, stack, onNight } = opts;
	const GL = [initGL(shade), initGL(glow)];
	if (!GL[0] || !GL[1]) {
		return () => {};
	}
	const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

	let cardC = [0, 0];
	let cardHalf = [1, 1];
	let cardR = 0;
	let dirty = true;
	let lampPos = [0, 0];

	function measureCard() {
		const card = stack.querySelector<HTMLElement>('.auth-sheet[data-slot="0"] .card');
		if (!card) return;
		const r = card.getBoundingClientRect();
		cardC = [(r.left + r.width / 2) * LIGHT_SCALE, (r.top + r.height / 2) * LIGHT_SCALE];
		cardHalf = [(card.clientWidth / 2) * LIGHT_SCALE, (card.clientHeight / 2) * LIGHT_SCALE];
		cardR = (-1.6 * Math.PI) / 180;
		lampPos = [cardC[0], cardC[1]];
		dirty = true;
	}

	function resize() {
		for (const c of [shade, glow]) {
			c.width = Math.max(2, innerWidth * LIGHT_SCALE);
			c.height = Math.max(2, innerHeight * LIGHT_SCALE);
		}
		measureCard();
	}

	const autoHour = () => {
		const d = new Date();
		return d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600;
	};
	let hour = autoHour();

	/** Tweens toward targets(); starts off, eases up. */
	const cur = new Array(15).fill(0);

	function draw(G: GLProgram, pass: number) {
		const { gl, prog, u } = G;
		gl.viewport(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight);
		gl.useProgram(prog);
		gl.uniform2f(u.res, gl.drawingBufferWidth, gl.drawingBufferHeight);
		gl.uniform1f(u.pass, pass);
		gl.uniform1f(u.dark, cur[0]);
		gl.uniform3f(u.amb, cur[1], cur[2], cur[3]);
		gl.uniform2f(u.sunPos, cur[4], cur[5]);
		gl.uniform3f(u.sunCol, cur[6], cur[7], cur[8]);
		gl.uniform1f(u.sun, cur[9]);
		gl.uniform1f(u.blinds, cur[10]);
		gl.uniform1f(u.sunStr, SUN_STR);
		gl.uniform2f(u.cardC, cardC[0], cardC[1]);
		gl.uniform2f(u.cardHalf, cardHalf[0], cardHalf[1]);
		gl.uniform1f(u.cardR, cardR);
		gl.uniform1f(u.lamp, cur[11]);
		gl.uniform1f(u.lampStr, LAMP_STR);
		gl.uniform1f(u.shape, SHAPE);
		gl.uniform2f(u.lampPos, lampPos[0], lampPos[1]);
		gl.uniform1f(u.falloff, FALLOFF);
		gl.uniform3f(u.lampCol, cur[12], cur[13], cur[14]);
		gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
	}
	const render = () => {
		draw(GL[0]!, 0);
		draw(GL[1]!, 1);
	};

	let last = performance.now();
	let nightState: boolean | null = null;
	let raf = 0;

	function frame(now: number) {
		const dt = Math.min(0.1, (now - last) / 1000);
		last = now;
		hour = autoHour();
		const tg = targets(hour);
		const k = reducedMotion ? 1 : 1 - Math.exp(-dt * 4);
		let maxD = 0;
		for (let i = 0; i < 15; i += 1) {
			const d = tg[i] - cur[i];
			maxD = Math.max(maxD, Math.abs(d));
			cur[i] += d * k;
		}
		if (maxD > 0.0004 || dirty) {
			render();
			dirty = false;
		}
		const night = isNight(hour);
		if (night !== nightState) {
			nightState = night;
			onNight?.(night);
		}
		raf = requestAnimationFrame(frame);
	}

	resize();
	addEventListener('resize', resize);
	raf = requestAnimationFrame(frame);
	return () => {
		cancelAnimationFrame(raf);
		removeEventListener('resize', resize);
	};
}
