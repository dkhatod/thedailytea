import {
	accentOn,
	contrastRatio,
	luminance,
	matOn,
	mutedColour,
	textColourOn,
	type Palette
} from '../curated/page-plan';
import type { PaperTone } from './settings';

export interface PaperToneTokens {
	paper: string;
	paperHi: string;
	ink: string;
	inkSoft: string;
	muted: string;
	rule: string;
	ruleStrong: string;
	accent: string;
	grain: number;
	desk: string;
}

export const PAPER_TONES: Record<PaperTone, PaperToneTokens> = {
	newsprint: {
		paper: '#f2e6c6',
		paperHi: '#faf3e0',
		ink: '#29221b',
		inkSoft: '#4a3e2e',
		muted: '#79674b',
		rule: '#c3ad89',
		ruleStrong: '#54412a',
		accent: '#a2702a',
		grain: 0.5,
		desk: '#2a251f'
	},
	bright: {
		paper: '#faf8f1',
		paperHi: '#fffefb',
		ink: '#201c17',
		inkSoft: '#3d372f',
		muted: '#6d6355',
		rule: '#b9b1a1',
		ruleStrong: '#463d31',
		accent: '#8a5f1f',
		grain: 0.34,
		desk: '#2a251f'
	}
};

export const PAPER_TONE_CONTEXT = 'tdt-paper-tone';
export type PaperToneReader = () => PaperTone;

function channels(hex: string): [number, number, number] | null {
	if (!/^#[0-9a-f]{6}$/i.test(hex)) return null;
	return [1, 3, 5].map((at) => Number.parseInt(hex.slice(at, at + 2), 16)) as [
		number,
		number,
		number
	];
}

function mix(from: string, to: string, share: number): string {
	const a = channels(from);
	const b = channels(to);
	if (!a || !b) return from;
	const at = Math.min(1, Math.max(0, share));
	return (
		'#' +
		a
			.map((channel, index) => Math.round(channel * (1 - at) + b[index] * at))
			.map((channel) => channel.toString(16).padStart(2, '0'))
			.join('')
	);
}

function shareBetween(value: string, from: string, to: string): number | null {
	const v = channels(value);
	const a = channels(from);
	const b = channels(to);
	if (!v || !a || !b) return null;
	let dot = 0;
	let norm = 0;
	for (let index = 0; index < 3; index += 1) {
		const step = b[index] - a[index];
		dot += (v[index] - a[index]) * step;
		norm += step * step;
	}
	if (norm === 0) return 0;
	return Math.min(1, Math.max(0, dot / norm));
}

function remap(
	value: string | null | undefined,
	fromGround: string,
	fromInk: string,
	toGround: string,
	toInk: string
): string | null | undefined {
	if (!value) return value;
	const share = shareBetween(value, fromGround, fromInk);
	if (share === null) return value;
	return mix(toGround, toInk, share);
}

function readable(colour: string, original: string, ground: string, toward: string): string {
	if (!channels(colour) || !channels(original) || !channels(ground)) return colour;
	const before = contrastRatio(colour, original);
	const after = contrastRatio(colour, ground);
	if (before === null || after === null) return colour;
	if (after >= before) return colour;
	for (let step = 1; step <= 100; step += 1) {
		const candidate = mix(colour, toward, step / 100);
		const ratio = contrastRatio(candidate, ground);
		if (ratio !== null && ratio >= before) return candidate;
	}
	return toward;
}

function tonePalette(base: Palette, stocked: boolean, tokens: PaperToneTokens): Palette | null {
	const original = stocked ? base.stock : base.paper;
	const light = luminance(original);
	if (light === null || light < 0.5) return null;
	const paper = tokens.paperHi;
	const stock = tokens.paper;
	const ground = stocked ? stock : paper;
	const type = tokens.ink;
	const accent = readable(base.accent, original, ground, type);
	const accentPaper = base.accent_paper ? readable(base.accent_paper, original, ground, type) : null;
	return {
		...base,
		paper,
		stock,
		ink: type,
		soft: tokens.inkSoft,
		muted_stock: base.muted_stock ? tokens.inkSoft : base.muted_stock,
		accent,
		accent_paper: accentPaper,
		mat:
			remap(base.mat, base.paper, base.accent_paper ?? base.accent, paper, accentPaper ?? accent) ??
			base.mat,
		mat_stock: remap(base.mat_stock, base.stock, base.accent, stock, accent) ?? base.mat_stock,
		hair: remap(base.hair, base.paper, base.ink, paper, type) ?? null,
		mid: remap(base.mid, base.paper, base.ink, paper, type) ?? null,
		head: remap(base.head, base.paper, base.ink, paper, type) ?? null,
		hair_stock: remap(base.hair_stock, base.stock, base.chalk, stock, type) ?? null,
		mid_stock: remap(base.mid_stock, base.stock, base.chalk, stock, type) ?? null,
		head_stock: remap(base.head_stock, base.stock, base.chalk, stock, type) ?? null
	};
}

export function resolvePagePaint(
	base: Palette,
	stocked: boolean,
	tone?: PaperTone
): { background: string; palette: Palette } {
	const source = (tone ? tonePalette(base, stocked, PAPER_TONES[tone]) : null) ?? base;
	const background = stocked ? source.stock : source.paper;
	const ink = textColourOn(source, background);
	return {
		background,
		palette: {
			...source,
			ink,
			soft: stocked ? source.muted_stock || mutedColour(ink) : source.soft || mutedColour(ink),
			accent: accentOn(source, background),
			mat: matOn(source, background),
			hair: (stocked ? source.hair_stock : source.hair) ?? ink,
			mid: (stocked ? source.mid_stock : source.mid) ?? ink,
			head: (stocked ? source.head_stock : source.head) ?? ink
		}
	};
}

export function paperToneCss(tone: PaperTone): string {
	const tokens = PAPER_TONES[tone];
	return (
		`--paper: ${tokens.paper}; --paper-hi: ${tokens.paperHi}; ` +
		`--ink: ${tokens.ink}; --ink-soft: ${tokens.inkSoft}; --muted: ${tokens.muted}; ` +
		`--rule: ${tokens.rule}; --rule-strong: ${tokens.ruleStrong}; --accent: ${tokens.accent}; ` +
		`--grain: ${tokens.grain}; --desk: ${tokens.desk}; --reader-desk: ${tokens.desk}; ` +
		`--paper-tone-newsprint: ${PAPER_TONES.newsprint.paper}; ` +
		`--paper-tone-bright: ${PAPER_TONES.bright.paper};`
	);
}
