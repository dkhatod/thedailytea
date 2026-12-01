/**
 * The edition's own Mincho, as the plan carries it (art-direction §8, `contracts/faces.py`).
 *
 * A Japanese title is set in one hand. The movement's kana cut cannot draw a kanji, so the
 * composer cuts the same Mincho to exactly the edition's own title glyphs and the plan
 * carries the result: a family, its base cut, and the woff2 itself. The reader declares the
 * face once per glyph set and stacks it in front of the movement's own cut, so a kanji and
 * a kana of one title are drawn by one design.
 *
 * The plan carries the bytes because a font is part of what the page draws, and the browser
 * talks only to SvelteKit: no route, no second request, and no cache to keep in step with the
 * composed plan. The hash is the glyph set's, so two editions that print the same glyphs
 * carry the same face.
 */
import { faceVar, type FaceRole } from './faces';
import type { NativeFace } from './page-plan';

/** The `@font-face` rule a carried face needs, or `''` when the plan carries none. */
export function faceRule(face: NativeFace | null | undefined): string {
	if (!face) return '';
	return [
		'@font-face {',
		`\tfont-family: '${face.family}';`,
		`\tsrc: url(data:font/woff2;base64,${face.woff2_b64}) format('woff2');`,
		'\tfont-weight: 400;',
		'\tfont-style: normal;',
		'\tfont-display: block;',
		'}'
	].join('\n');
}

/** The stack a role prints through: the edition's face, then the movement's own cut. */
export function nativeStack(face: NativeFace | null | undefined, section?: string | null): string {
	const base = faceVar('native' satisfies FaceRole, section);
	return face ? `'${face.family}', ${base}` : base;
}

/**
 * Declare the carried face in the document, once per glyph set.
 *
 * A `@font-face` is document-wide and a plan draws fifteen pages, so the face is installed
 * by its hash and the second page asking for it is a no-op. Server rendering has no
 * document; there the sheet's own `@font-face` is the plan's, and a browser binds it on
 * hydration before a page paints its title.
 */
const installed = new Set<string>();

export function ensureNativeFace(face: NativeFace | null | undefined): void {
	if (!face || installed.has(face.hash) || typeof document === 'undefined') return;
	installed.add(face.hash);
	const style = document.createElement('style');
	style.dataset.curatedNativeFace = face.hash;
	style.textContent = faceRule(face);
	document.head.appendChild(style);
}
