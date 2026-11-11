/**
 * The text each look draws, taken from the frozen facet view (ADR-0039 §4).
 *
 * These are the same joins the composer measured (`backend/app/composition/
 * look_measure.py`), so text and rows are counted from one definition. A look
 * never reads a type payload.
 */
import type { Facets } from '../layout/types';

/** `a · b · c`, skipping what the item does not have. */
export function joined(...values: (string | undefined)[]): string {
	return values.filter((value): value is string => Boolean(value)).join(' · ');
}

/** A listings line: the title, then what else it carries. */
export function joinedLine(facets: Facets): string {
	return joined(facets.title, facets.subtitle, facets.badge);
}

/** A row's meta line: who and where, never the summary. */
export function metaLine(facets: Facets): string {
	return joined(facets.subtitle, facets.place, facets.badge);
}

/** The clock stub beside an agenda entry, or null when it has no time. */
export function clockOf(iso: string | undefined, timeZone: string): string | null {
	if (!iso) return null;
	const at = new Date(iso);
	if (Number.isNaN(at.getTime())) return null;
	return new Intl.DateTimeFormat('en-GB', {
		hour: '2-digit',
		minute: '2-digit',
		hour12: false,
		timeZone
	}).format(at);
}

/** A video's length, `4:05`; null when the item has none. */
export function durationOf(facets: Facets): string | null {
	if (facets.durationS === undefined) return null;
	const minutes = Math.floor(facets.durationS / 60);
	const seconds = String(facets.durationS % 60).padStart(2, '0');
	return `${minutes}:${seconds}`;
}
