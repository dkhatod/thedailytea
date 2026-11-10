/**
 * Why a section's posts are missing from the draft (ADR-0070).
 *
 * The composer refuses a post whose body it cannot prove is the whole story: a
 * paywalled preview, or a post whose paywall could not be checked. It is right
 * to refuse, and the reader is still owed a reason — a section that prints
 * nothing looks like a broken source, and telling them to widen the look-back
 * would send them to a setting that cannot bring the post back (ADR-0061,
 * `docs/paper-flow-design.md` §5).
 *
 * The counts come from the section's own fill reading, so they are scoped to
 * what that section would have used: its feed, its window and the seen set. A
 * post that is old, or already printed, was never held back from it.
 *
 * Every line carries its own key. Two sources may share a display name and land
 * on the same counts, so the keyed list may not be keyed by the sentence.
 */

/** Posts one section would have considered, but could not prove printable. */
export interface HeldBack {
	/** The profile's alias: unique per paper, and stable across a rename. */
	source: string;
	/** What the reader sees on the sources page. */
	name: string;
	/** Paid posts the paper holds no whole copy of. */
	paid: number;
	/** Posts whose paywall nobody could check. */
	unverified: number;
}

/** One line of the note, with the key that identifies it. */
export interface HeldBackLine {
	key: string;
	text: string;
}

function posts(n: number): string {
	return `${n} post${n === 1 ? '' : 's'}`;
}

function sentence(one: HeldBack): string {
	const reasons = [
		one.paid > 0 ? `${one.paid} for paying subscribers` : null,
		one.unverified > 0 ? `${one.unverified} it could not vouch for` : null
	].filter((reason): reason is string => reason !== null);
	const name = one.name.trim() === '' ? one.source : one.name;
	return `${name} held back ${posts(one.paid + one.unverified)} (${reasons.join(', ')}).`;
}

/**
 * The note beside a section's fill line: one line per source, then the rules
 * that apply. Nothing is said when nothing was refused.
 */
export function heldBackLines(held: readonly HeldBack[]): HeldBackLine[] {
	const lines: HeldBackLine[] = held.map((one) => ({
		key: `source:${one.source}`,
		text: sentence(one)
	}));
	if (held.some((one) => one.unverified > 0)) {
		lines.push({
			key: 'hint:unverified',
			text: 'The paper prints only a post it can prove is whole, and this one could not say.'
		});
	}
	if (held.some((one) => one.paid > 0)) {
		lines.push({
			key: 'hint:paid',
			text: 'Add your own login for that source to print the posts you subscribe to.'
		});
	}
	return lines;
}
