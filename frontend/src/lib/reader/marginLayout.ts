/**
 * Placing margin comments beside the words they belong to.
 *
 * Each card wants to start at its anchor's vertical offset in the text. Cards
 * are taller than one line, so two anchors a line apart collide. The rule is
 * push-down: a card keeps its anchor's offset when it can, and otherwise sits
 * just below the previous card. Nothing overlaps, no card is dropped, and the
 * order on screen is the order in the text.
 *
 * Pure: the caller measures, this decides.
 */

export interface MarginAnchor {
	id: string;
	/** Where the anchor sits, relative to the top of the text column. */
	top: number;
	/** How tall this card is, once rendered. */
	height: number;
}

export interface PlacedCard {
	id: string;
	top: number;
	/** True when the card had to move down to clear the one before it. */
	pushed: boolean;
}

export interface MarginLayout {
	placed: PlacedCard[];
	/** The tallest bottom edge, so the column can reserve enough space. */
	height: number;
}

export function layoutMargin(anchors: MarginAnchor[], gap = 10): MarginLayout {
	const ordered = [...anchors].sort((a, b) => a.top - b.top || a.id.localeCompare(b.id));
	const placed: PlacedCard[] = [];
	let floor = 0;

	for (const anchor of ordered) {
		const wanted = Math.max(0, anchor.top);
		const top = Math.max(wanted, floor);
		// A zero-height card still occupies its line, so the gap is never negative.
		floor = top + Math.max(0, anchor.height) + gap;
		placed.push({ id: anchor.id, top, pushed: top > wanted });
	}

	return { placed, height: placed.length ? floor - gap : 0 };
}

/** The offset a card wants, from a measured anchor and the column's own origin. */
export function anchorOffset(anchorTop: number, columnTop: number, scrollTop = 0): number {
	return anchorTop - columnTop + scrollTop;
}
