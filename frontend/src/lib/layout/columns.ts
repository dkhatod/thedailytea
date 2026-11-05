/**
 * Tailwind only emits classes it can see as whole strings, so the column
 * classes for the two-column page are written out, not built.
 * Below 900px the page is a single column.
 */
const SPAN: Record<number, string> = {
	1: 'min-[900px]:col-span-1',
	2: 'min-[900px]:col-span-2'
};

const COLUMNS: Record<number, string> = {
	1: '',
	2: 'min-[900px]:columns-2'
};

function clamp(span: number): number {
	return Math.min(2, Math.max(1, Math.round(span)));
}

/** Grid placement on the two-column page. */
export function pageSpan(span: number): string {
	return SPAN[clamp(span)];
}

/** How many text columns a story of this width is set in (never more than two). */
export function textColumnClass(span: number): string {
	return COLUMNS[clamp(span)];
}

const ORDER = [
	'order-1', 'order-2', 'order-3', 'order-4', 'order-5', 'order-6', 'order-7', 'order-8',
	'order-9', 'order-10', 'order-11', 'order-12', 'order-last'
];

/** Keeps document order when the two page columns collapse into one. */
export function orderClass(index: number): string {
	return ORDER[Math.min(index, ORDER.length - 1)];
}
