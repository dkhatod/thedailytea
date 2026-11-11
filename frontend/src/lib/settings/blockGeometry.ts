/**
 * What a block prints as, in the reader's words (ADR-0076; Q49, Q50, Q54, Q57).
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
 * The words are the menus' own, so a look is called Story wherever it is named.
 */
import {
	DERIVED,
	LOOK_CHOICES,
	SIZED_LOOKS,
	WIDTH_CHOICES,
	type Block,
	type Layout,
	type ResolvedBlock,
	type Section
} from '../paper/layout';

/** One of the three keys a block may leave to the composer. */
export type GeometryField = 'look' | 'width' | 'height';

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
 */
export function derivedNote(block: Block): string {
	const parts: string[] = [];
	if (!isChosen(block, 'look')) parts.push(`prints as ${lookLabel(printedLook(block))}`);
	if (!isChosen(block, 'width')) parts.push(`${widthLabel(printedWidth(block)).toLowerCase()} width`);
	return parts.join(' · ');
}

/** The "no choice" option's name: what it means, and what it prints as. */
export function derivedLabel(block: Block, field: GeometryField): string {
	if (field === 'look') {
		return block.resolved
			? `No choice — the paper prints ${lookLabel(printedLook(block))}`
			: 'No choice — the paper decides';
	}
	if (field === 'width') return 'No choice — the composer chooses the width';
	return 'No choice — the entries decide the height';
}

/** One sentence stating what a derived field prints as, under its name. */
export function derivedSentence(block: Block, field: GeometryField): string {
	if (field === 'look') {
		return block.resolved
			? `Prints as ${lookLabel(printedLook(block))}. The page may still narrow it.`
			: 'The composer picks the look the items suit.';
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

/**
 * Carry the server's answer across a save.
 *
 * A save answers with the layout it wrote, and a written layout holds only what
 * a person chose, so `resolved` comes back absent. The answer is the composer's
 * statement about the block's role and media, and this surface never edits
 * either, so the one already read is still true and stays on screen — display
 * only, never saved. A block the answer does not cover (a block just added, or
 * the preset a reset wrote) has none until the page is read again, and says the
 * composer decides.
 */
export function carryResolved(previous: Layout, next: Layout): Layout {
	const known = new Map<string, { block: Block; resolved: ResolvedBlock }>();
	for (const section of previous.sections ?? []) {
		for (const block of section.blocks ?? []) {
			if (!block.resolved) continue;
			known.set(`${section.key}:${block.key}`, { block, resolved: block.resolved });
		}
	}
	if (known.size === 0) return next;
	return {
		...next,
		sections: (next.sections ?? []).map(
			(section: Section): Section => ({
				...section,
				blocks: section.blocks?.map((block) => {
					const before = known.get(`${section.key}:${block.key}`);
					// The same role and media are the same question: a preset that reused
					// a key for another style is a different block.
					if (!before || block.resolved) return block;
					const same = before.block.style === block.style;
					const sameMedia =
						(before.block.selection?.media ?? null) === (block.selection?.media ?? null);
					return same && sameMedia ? { ...block, resolved: before.resolved } : block;
				})
			})
		)
	};
}
