import type { SectionFill } from './preview';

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
export function fillLine(row: SectionFill, fullest: boolean, cap: number | null): string {
	const pages =
		row.allowance === null
			? 'as many pages as it needs'
			: `${row.used} of ${row.allowance} page${row.allowance === 1 ? '' : 's'}`;
	const scope = fullest ? 'held, window off' : 'in this window';
	if (row.quiet) {
		return `${row.title} · ${pages} · nothing ${scope} — check the source if you expected news`;
	}
	const stories = `${row.placed} of ${row.available} item${row.available === 1 ? '' : 's'}`;
	const line = `${row.title} · ${pages} · ${stories} ${scope}`;
	if (row.placed >= row.available) return line;
	if (cap !== null && row.placed >= cap) {
		return `${line} — its blocks take ${cap} at most`;
	}
	return line;
}
