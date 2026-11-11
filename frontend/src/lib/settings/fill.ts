import type { PreviewMode, SectionFill } from './preview';

/**
 * Who stopped the section: its blocks, or the pool.
 *
 * A block's `max` is a hard cap on how many stories it takes, and the section
 * `cap` and page allowance sit under it (docs/composition.md). So a section with
 * ten pages of allowance and a rail that takes four never prints more than five
 * stories, and the paper is right to stop. The fill line has to say that, or an
 * allowance the blocks cannot reach looks like a composer bug.
 */
export function blockCap(blocks: readonly { max?: number }[] | undefined): number | null {
	if (!blocks?.length) return null;
	let total = 0;
	for (const block of blocks) {
		if (typeof block.max !== 'number') return null;
		total += block.max;
	}
	return total;
}

/**
 * How full one section came out, in one sentence, and why it stopped there.
 *
 * The ledger: pages spent against pages allowed, then stories placed against
 * stories the sources held. The reason is appended only when it is not obvious
 * from the numbers alone.
 */
export function fillLine(row: SectionFill, mode: PreviewMode, cap: number | null): string {
	const pages =
		row.allowance === null
			? 'as many pages as it needs'
			: `${row.used} of ${row.allowance} page${row.allowance === 1 ? '' : 's'}`;
	// The letter is what a reader navigates by. It comes from the composer, so
	// "Art · B1" is the page the paper prints, not the page it is expected to.
	const where = row.startsOn ? `starts ${row.startsOn} · ` : '';
	// A sketch's "available" counts the samples it made, so saying "held" there
	// would be a lie about the reader's own sources.
	const scope =
		mode === 'today' ? 'in this window' : mode === 'fullest' ? 'held, window off' : 'as samples';
	if (row.quiet) {
		return mode === 'sketch'
			? `${row.title} · ${pages} · nothing to sketch from — add a source that carries it`
			: `${row.title} · ${pages} · nothing ${scope} — check the source if you expected news`;
	}
	const stories = `${row.placed} of ${row.available} item${row.available === 1 ? '' : 's'}`;
	const line = `${row.title} · ${where}${pages} · ${stories} ${scope}`;
	if (row.placed >= row.available) return line;
	if (cap !== null && row.placed >= cap) {
		return `${line} — its blocks take ${cap} at most`;
	}
	return line;
}

/**
 * What a sketch says about the paper it could not fit.
 *
 * A shape may ask for more pages than any paper holds — that is the answer to
 * "how full could this be", not an error. It stops at the ceiling and says so:
 * how many pages it asked for, how many the paper prints, and how many stories
 * the last page could not take. Sentence-shaped because the numbers alone (a
 * section reading "30 of 24 pages") invite the reader to think they misread.
 */
export function sketchNote(
	asked: number,
	pageCeiling: number | null,
	ceilingCuts: number
): string | null {
	if (pageCeiling === null || ceilingCuts === 0) return null;
	const pages = `${asked} page${asked === 1 ? '' : 's'}`;
	const held = `${pageCeiling} page${pageCeiling === 1 ? '' : 's'}`;
	const lost = `${ceilingCuts} ${ceilingCuts === 1 ? 'story' : 'stories'}`;
	return `Your sections ask for ${pages}; the paper holds ${held}. The drawing stops at the last page and leaves ${lost} off — lower a section's length to see it whole.`;
}

/** The pages the sections asked for, from the fill reading: `null` is "as needed". */
export function pagesAsked(fill: readonly SectionFill[]): number {
	let total = 0;
	for (const row of fill) {
		if (row.allowance === null) return 0;
		total += row.allowance;
	}
	return total;
}

/**
 * The paper's own arithmetic, from the layout alone.
 *
 * A section's allowance is a page count the reader types. Their sum against the
 * paper's ceiling is a fact about the draft — no compose, no wait, no failure —
 * and it is the fact a reader needs *while typing*, not after asking for a
 * drawing. `null` means "no shortfall, or nothing to claim": one section with no
 * page limit has no total, so there is no honest number to print.
 */
export function ceilingShortfall(
	asked: number,
	pageCeiling: number | null
): { asked: number; ceiling: number } | null {
	if (asked === 0 || pageCeiling === null || asked <= pageCeiling) return null;
	return { asked, ceiling: pageCeiling };
}
