/**
 * What a block prints as, in the reader's words (ADR-0076; Q49, Q50, Q54, Q57, Q65).
 *
 * A block's look, width and height are the composer's unless a person chooses
 * them. The answer is not computed here: the server sends it beside the layout
 * as `resolved`, with `composition/block_defaults.py` as the one author, so the
 * row and the page cannot disagree and this file holds no second table to drift.
 *
 * Two words carry the model:
 *
 * - **derived** — the block names nothing, so the composer decides. Nothing is
 *   stored, and a save leaves the key absent.
 * - **chosen** — the reader picked a value, and it is stored exactly as written.
 *
 * The answer has a third case the words must respect: the server may name a look
 * *conditionally* (`selection-pins:<kind>`, which holds only if the block prints)
 * or decline it (`because` of `depends-on-items` or `nothing-to-print`).
 * `lookClaim` is the one reading of that vocabulary; every sentence here asks it.
 *
 * The words are the menus' own, so a look is called Story wherever it is named.
 */
import {
	DERIVED,
	LOOK_CHOICES,
	SIZED_LOOKS,
	WIDTH_CHOICES,
	type Block
} from '../paper/layout';

/** One of the three keys a block may leave to the composer. */
export type GeometryField = 'look' | 'width' | 'height';

/**
 * How sure the server is about the look, which decides how the surface says it
 * (Q65). Two of its five `because` values leave the answer open:
 *
 * - `selection-pins:<kind>` is a **conditional**: the block prints as that kind
 *   decides *if it prints at all*, because the composer reads the kinds of the
 *   items it placed, not the kinds the selection names (Q63).
 * - `depends-on-items` and `nothing-to-print` name no look at all: the day's items
 *   decide, or the block is capped at no items and nothing can print.
 */
type LookClaim =
	| { kind: 'stated'; label: string }
	| { kind: 'pinned'; label: string }
	| { kind: 'items' }
	| { kind: 'nothing' };

/** The `because` prefix of a conditional answer, and the two that decline. */
const PINS = 'selection-pins:';
const NOTHING_TO_PRINT = 'nothing-to-print';

type Named = { value: string; label: string };

function labelOf(choices: Named[], value: string): string {
	return choices.find((choice) => choice.value === value)?.label ?? value;
}

export function lookLabel(value: string): string {
	return labelOf(LOOK_CHOICES, value);
}

export function widthLabel(value: string): string {
	return labelOf(WIDTH_CHOICES, value);
}

/** Whether the reader named this key themselves, rather than leaving it silent. */
export function isChosen(block: Block, field: GeometryField): boolean {
	return block[field] !== undefined;
}

/**
 * The look the block prints as.
 *
 * The server's answer comes first: it is the composer's own resolution, so a
 * look a rule narrowed (a tile in a rail prints as a list) is named as it will
 * print. `auto` is the honest answer when nothing is known — a block with no
 * style prints as whatever its items are, and the settings page never reads
 * items, so it must not guess.
 */
export function printedLook(block: Block): string {
	return block.resolved?.look ?? block.look ?? 'auto';
}

/**
 * The block's look as the surface may say it: a fact, a conditional, or neither.
 *
 * A `null` look is the server declining, and `because` says which way: a block the
 * day's items decide has no look to name, and one capped at no items has none to
 * print either. Reading `because` here rather than at each menu keeps one
 * translation of the payload's vocabulary.
 */
export function lookClaim(block: Block): LookClaim {
	const resolved = block.resolved;
	if (!resolved?.look) {
		return { kind: resolved?.because === NOTHING_TO_PRINT ? 'nothing' : 'items' };
	}
	const label = lookLabel(resolved.look);
	return resolved.because.startsWith(PINS)
		? { kind: 'pinned', label }
		: { kind: 'stated', label };
}

export function printedWidth(block: Block): string {
	return block.resolved?.width ?? block.width ?? 'auto';
}

/** Whether a size can stop this block at all: only a look of whole entries. */
export function isSized(block: Block): boolean {
	return SIZED_LOOKS.has(printedLook(block));
}

/**
 * The row's note: the look and the width the block left to the composer, and
 * what they will be. A chosen look or width is named by `summarizeBlock`
 * already, so this says each one once — silence and a choice are different
 * statements, and the reader should see which is which without opening
 * anything.
 *
 * A pinned look carries its condition here too. The note is the one place most
 * readers meet the answer, so a flat "prints as Covers" there is the same
 * overclaim the panel was fixed for.
 */
export function derivedNote(block: Block): string {
	const parts: string[] = [];
	if (!isChosen(block, 'look')) parts.push(lookNote(block));
	if (!isChosen(block, 'width')) parts.push(`${widthLabel(printedWidth(block)).toLowerCase()} width`);
	return parts.join(' · ');
}

/** What the note says about a look the reader left to the paper. */
function lookNote(block: Block): string {
	const claim = lookClaim(block);
	if (claim.kind === 'pinned') return `prints as ${claim.label} if it prints`;
	if (claim.kind === 'stated') return `prints as ${claim.label}`;
	if (claim.kind === 'nothing') return 'prints nothing';
	return `prints as ${lookLabel(printedLook(block))}`;
}

/** The "no choice" option's name: what it means, and what it prints as. */
export function derivedLabel(block: Block, field: GeometryField): string {
	if (field === 'look') {
		const claim = lookClaim(block);
		if (claim.kind === 'stated') return `No choice — the paper prints ${claim.label}`;
		// The condition is the sentence's, not a footnote: a block with no items
		// prints nothing at all, so the look is a promise only for a day it fills.
		if (claim.kind === 'pinned') return `No choice — prints as ${claim.label} if it prints`;
		if (claim.kind === 'nothing') return 'No choice — this block prints nothing';
		return 'No choice — the paper decides';
	}
	if (field === 'width') return 'No choice — the composer chooses the width';
	return 'No choice — the entries decide the height';
}

/** One sentence stating what a derived field prints as, under its name. */
export function derivedSentence(block: Block, field: GeometryField): string {
	if (field === 'look') {
		const claim = lookClaim(block);
		if (claim.kind === 'stated') {
			return `Prints as ${claim.label}. The page may still narrow it.`;
		}
		if (claim.kind === 'pinned') {
			return `Prints as ${claim.label} if it prints: the paper picks from the items it finds.`;
		}
		if (claim.kind === 'nothing') return 'Prints nothing: this block allows no items.';
		return 'The composer picks the look the items suit.';
	}
	if (field === 'width') return 'Automatic: the composer chooses the width.';
	return 'As needed: the entries decide how tall it is.';
}

/** The radio value for a field: the reader's choice, or the silence marker. */
export function fieldValue(block: Block, field: GeometryField): string {
	return block[field] ?? DERIVED;
}

/**
 * Store one field, or clear it back to the composer's.
 *
 * `DERIVED` deletes the key rather than writing the derived value in: a stored
 * default freezes today's answer into the paper (ADR-0076).
 */
export function chooseGeometry(block: Block, field: GeometryField, value: string): void {
	if (value === DERIVED) delete block[field];
	else block[field] = value;
}
