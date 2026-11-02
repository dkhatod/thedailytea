import type { SectionFill } from './preview';

/** One sheet a section was allowed but did not fill. */
export interface SpareSheet {
	sectionKey: string;
	title: string;
	/** Which page of the allowance this sheet is: 2 of 10, and so on. */
	at: number;
	/** The section's whole allowance, so the sheet can say "2 of 10". */
	of: number;
}

/**
 * The sheets a section was allowed and did not fill.
 *
 * A section's `pages` is an allowance, not a promise (ADR-0047): a source that
 * holds five stories cannot fill ten pages. Fullest is the tab that answers
 * *how would this look when it is full*, so it draws the unspent allowance as
 * empty sheets. They are paper, not content: nothing prints on them, and every
 * one says so. Drawing them is the only way a reader can judge a shape that
 * needs stories they have not found yet.
 */
export function spareSheets(fill: readonly SectionFill[], fullest: boolean): SpareSheet[] {
	if (!fullest) return [];
	const out: SpareSheet[] = [];
	for (const row of fill) {
		if (row.allowance === null) continue;
		for (let at = row.used + 1; at <= row.allowance; at += 1) {
			out.push({ sectionKey: row.sectionKey, title: row.title, at, of: row.allowance });
		}
	}
	return out;
}
