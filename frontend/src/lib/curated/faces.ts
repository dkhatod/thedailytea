/**
 * The face roles a page resolves, and the variable each one prints through.
 *
 * `curated-fonts.css` is generated from the style's `faces` rows
 * (`backend/app/curated/styles/magazine/faces.json`, `scripts/export_faces.py`), and it
 * states one variable per role: `--curated-face-<role>` for the house hand and
 * `--curated-face-<scope>-<role>` for a movement's own faces.
 *
 * A page reads the roles its movement may bring — display, numeral, billing, native —
 * through the movement's scope, and the house hand as the fallback. `body` and `furniture`
 * are pinned to the house (art-direction §1), so they are printed here as constants and
 * never resolved per page: a movement cannot reach them.
 */

export type FaceRole = 'display' | 'numeral' | 'billing' | 'native' | 'body' | 'furniture';

/** The roles a movement may bring its own cut for. The house hand owns the other two. */
export const MOVEMENT_ROLES = ['display', 'numeral', 'billing', 'native'] as const;

/** The roles the house hand owns. No page overrides them (`contracts/faces.py` pins them). */
export const HOUSE_ROLES = ['body', 'furniture'] as const;

/**
 * The scopes a page's section resolves through, narrowest first.
 *
 * A subsection is its movement's face unless it states its own scope: `watching.youtube`
 * asks for `watching-youtube` first, then `watching`. The variable name is a lower-case
 * CSS word, which is the rule `contracts/faces.py` validates a stated scope against.
 */
export function scopes(section?: string | null): string[] {
	const parts = (section ?? '')
		.toLowerCase()
		.split('.')
		.map((part) => part.replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, ''))
		.filter(Boolean);
	const words: string[] = [];
	for (let index = parts.length; index > 0; index -= 1) words.push(parts.slice(0, index).join('-'));
	return words;
}

/** The stack a role prints through on a page of this section: its scope, then the house hand. */
export function faceVar(role: FaceRole, section?: string | null): string {
	const house = `var(--curated-face-${role})`;
	return scopes(section).reduceRight(
		(inner, scope) => `var(--curated-face-${scope}-${role}, ${inner})`,
		house
	);
}
