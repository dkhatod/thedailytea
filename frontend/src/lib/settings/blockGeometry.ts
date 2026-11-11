/**
 * What a block prints as, in the reader's words (ADR-0076; Q49, Q50, Q54, Q57, Q65, Q70).
 *
 * A block's look, width and height are the composer's unless a person chooses
 * them. The answer is not computed here: the server sends it beside the layout
 * as `resolved`, with `composition/block_defaults.py` as the one author, so the
 * row and the page cannot disagree and this file holds no second table to drift.
 *
 * Three words carry the model:
 *
 * - **derived** — the block names nothing, so the composer decides. Nothing is
 *   stored, and a save leaves the key absent.
 * - **chosen** — the reader picked a value, and it is stored exactly as written.
 * - **moved** — the reader picked a look and the composer printed another. A lead
 *   is a story, so a tile chosen for one prints as a story. The server sends both
 *   facts (`chosen` and `resolved`, with `because` and `adjusted_from`), and the
 *   surface says both in words: it may never show the choice alone (Q70).
 *
 * The answer has two more cases the words must respect: the server may name a look
 * *conditionally* (`decided_by` of `selection-pins`, which holds only if the block
 * prints) or decline it (`decided_by.kind` of `paper`). `lookClaim` is the one
 * reading of that vocabulary; every sentence here asks it.
 *
 * **One word, one fact** (Q73). `hasStoredValue` is the form's question — is this
 * key in the stored layout, so a radio shows it — and `chosen.*` is what the
 * surface *says*, because the answer to "did a person choose?" is the server's.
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
 * (Q65). Three of its values leave the choice and the page as two facts:
 *
 * - `pinned` is a **conditional**: the block prints as that kind decides *if it
 *   prints at all*, because the composer reads the kinds of the items it placed,
 *   not the kinds the selection names (Q63).
 * - `moved` is the composer overruling the reader: `adjusted_from` names the look
 *   they asked for, and the sentence must name both (Q70).
 * - `items` and `nothing` name no look at all: the day's items decide, or the
 *   block is capped at no items and nothing can print.
 */
type LookClaim =
	| { kind: 'stated'; label: string }
	| { kind: 'pinned'; label: string }
	| { kind: 'moved'; label: string; chosen: string; reason: string }
	| { kind: 'items' }
	| { kind: 'nothing' };

/** The `decided_by` code for a selection that pins one kind: a conditional answer. */
const PINNED_KIND = 'selection-pins';

/** The `decided_by` code for a block that allows no items: nothing can print. */
const NOTHING_TO_PRINT = 'nothing-to-print';

/** The composer's own code for "a role moved it" (`composition.looks.Because`). */
const BY_ROLE = 'role';

/** A role's name as a person reads it, so a sentence can say "a lead prints as". */
const ROLE_WORDS: Record<string, string> = {
	lead: 'a lead',
	story: 'a story',
	brief: 'a brief',
	rail: 'a rail',
	panel: 'a panel'
};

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

/**
 * Whether the form holds this key: is it in the stored layout?
 *
 * This is the form's question, not the answer's — a radio shows what a save would
 * write. What a person *chose* is the server's `chosen.*`, which `choseAnything`
 * reads (Q73).
 */
export function hasStoredValue(block: Block, field: GeometryField): boolean {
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
 * A `null` look is the server declining, and `decided_by` says which way: a block
 * the day's items decide has no look to name, and one capped at no items has none
 * to print either. Reading `decided_by` here rather than at each menu keeps one
 * translation of the answer's vocabulary.
 */
export function lookClaim(block: Block): LookClaim {
	const resolved = block.resolved;
	if (!resolved?.look) {
		// A look is named exactly when the paper's items are not the decider (Q75).
		return { kind: resolved?.decided_by?.code === NOTHING_TO_PRINT ? 'nothing' : 'items' };
	}
	const label = lookLabel(resolved.look);
	const chosen = chosenLook(block);
	// `adjusted_from` is the look the reader asked for, sent only when the
	// composer moved it, so this is the one reading of "a choice is not an
	// outcome" (Q70). It must also differ from what prints: a value moved to
	// itself is not a move.
	if (chosen !== null && resolved.adjusted_from && resolved.adjusted_from !== resolved.look) {
		return { kind: 'moved', label, chosen: lookLabel(chosen), reason: resolved.because ?? '' };
	}
	return resolved.decided_by?.code === PINNED_KIND
		? { kind: 'pinned', label }
		: { kind: 'stated', label };
}

/**
 * What the person set for the look, or `null` when they set none.
 *
 * The server's `chosen` wins when it is there; an older payload has no such key,
 * so the stored value answers instead. `auto` is the composer's own word for
 * "you decide" and is not a choice (Q70).
 */
function chosenLook(block: Block): string | null {
	return chosenOf(block).look;
}

/** The three values a person set, as the answer states them, or as the stored keys do. */
function chosenOf(block: Block): { look: string | null; width: string | null; height: string | null } {
	if (block.chosen) return block.chosen;
	return {
		look: storedChoice(block.look),
		width: storedChoice(block.width),
		height: storedChoice(block.height)
	};
}

/** A stored value as a choice: `auto` is the composer's word for "you decide" (Q70). */
function storedChoice(value: string | undefined): string | null {
	return value !== undefined && value !== 'auto' ? value : null;
}

/** Whether a person set anything at all, as the answer states it (Q73). */
export function choseAnything(block: Block): boolean {
	const chosen = chosenOf(block);
	return chosen.look !== null || chosen.width !== null || chosen.height !== null;
}

/**
 * The sentence for a look the composer moved, or `null` when it kept the choice.
 *
 * Both facts, in one sentence: *you chose Covers; a lead prints as Story*. The
 * reader's choice is never shown alone, and never hidden when it differs (Q70).
 * The reason is the composer's own code, so only `role` has a role to name.
 */
export function overrideNote(block: Block): string | null {
	const claim = lookClaim(block);
	if (claim.kind !== 'moved') return null;
	if (claim.reason === BY_ROLE) {
		const role = ROLE_WORDS[block.style ?? ''] ?? 'its role';
		return `You chose ${claim.chosen}; ${role} prints as ${claim.label}.`;
	}
	return `You chose ${claim.chosen}; it prints as ${claim.label}.`;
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
	// A look the composer moved is the paper's answer, so the row states it even
	// though the reader chose the value `summarizeBlock` already names (Q70).
	if (!hasStoredValue(block, 'look') || lookClaim(block).kind === 'moved') parts.push(lookNote(block));
	if (!hasStoredValue(block, 'width')) parts.push(`${widthLabel(printedWidth(block)).toLowerCase()} width`);
	return parts.join(' · ');
}

/** What the note says about a look the reader left to the paper, or had moved. */
function lookNote(block: Block): string {
	const claim = lookClaim(block);
	if (claim.kind === 'pinned') return `prints as ${claim.label} if it prints`;
	if (claim.kind === 'moved') return `prints as ${claim.label}, not ${claim.chosen.toLowerCase()}`;
	if (claim.kind === 'stated') return `prints as ${claim.label}`;
	if (claim.kind === 'nothing') return 'prints nothing';
	return `prints as ${lookLabel(printedLook(block))}`;
}

/** The "no choice" option's name: what it means, and what it prints as. */
export function derivedLabel(block: Block, field: GeometryField): string {
	if (field === 'look') {
		const claim = lookClaim(block);
		// A moved look is still a fact about the page: it prints as the role says.
		if (claim.kind === 'stated' || claim.kind === 'moved') {
			return `No choice — the paper prints ${claim.label}`;
		}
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
		if (claim.kind === 'stated' || claim.kind === 'moved') {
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
