/**
 * Why a source's posts are missing from the draft (ADR-0070).
 *
 * The composer refuses a post whose body it cannot prove is the whole story: a
 * paywalled preview, or a post whose paywall could not be checked. It is right
 * to refuse, and the reader is still owed a reason — a section that prints
 * nothing looks like a broken source, and telling them to widen the look-back
 * would send them to a setting that cannot bring the post back (ADR-0061, §13
 * of the looks design).
 *
 * The counts are frozen on the edition's source snapshot, so this reads the
 * answer the composer already wrote: `frozen_sources[alias].paywall =
 * {printable, refused_paid, refused_unverified}`. A source with no paywalled
 * items has no such key, and says nothing here.
 */

/** One source's posts the paper refused, and why. */
export interface HeldBack {
	/** The source's display name, as the edition froze it. */
	source: string;
	/** Paid posts the paper holds no whole copy of. */
	paid: number;
	/** Posts whose paywall nobody could check. */
	unverified: number;
}

function count(value: unknown): number {
	return typeof value === 'number' && Number.isFinite(value) ? value : 0;
}

function name(value: unknown, fallback: string): string {
	return typeof value === 'string' && value.trim() !== '' ? value.trim() : fallback;
}

/** The sources that held posts back, from a `frozen_sources` object. */
export function heldBackOf(frozen: unknown): HeldBack[] {
	if (!frozen || typeof frozen !== 'object') return [];
	const held: HeldBack[] = [];
	for (const [alias, raw] of Object.entries(frozen as Record<string, unknown>)) {
		if (!raw || typeof raw !== 'object') continue;
		const row = raw as Record<string, unknown>;
		const paywall = row.paywall;
		if (!paywall || typeof paywall !== 'object') continue;
		const counts = paywall as Record<string, unknown>;
		const paid = count(counts.refused_paid);
		const unverified = count(counts.refused_unverified);
		if (paid + unverified === 0) continue;
		held.push({ source: name(row.name, alias), paid, unverified });
	}
	return held;
}

function posts(n: number): string {
	return `${n} post${n === 1 ? '' : 's'}`;
}

function sentence(one: HeldBack): string {
	const reasons = [
		one.paid > 0 ? `${one.paid} for paying subscribers` : null,
		one.unverified > 0 ? `${one.unverified} it could not vouch for` : null
	].filter((reason): reason is string => reason !== null);
	return `${one.source} held back ${posts(one.paid + one.unverified)} (${reasons.join(', ')}).`;
}

/**
 * What the preview says about the posts the paper refused, one line per fact.
 *
 * The count first, so a reader knows their subjects are missing rather than
 * absent; then the rule in one sentence, because a refusal with no rule reads
 * as a bug. Nothing is said when nothing was refused.
 */
export function heldBackNote(held: readonly HeldBack[]): string[] {
	if (held.length === 0) return [];
	const lines = held.map(sentence);
	if (held.some((one) => one.unverified > 0)) {
		lines.push('The paper prints only a post it can prove is whole, and this one could not say.');
	}
	if (held.some((one) => one.paid > 0)) {
		lines.push('Add your own login for that source to print the posts you subscribe to.');
	}
	return lines;
}
