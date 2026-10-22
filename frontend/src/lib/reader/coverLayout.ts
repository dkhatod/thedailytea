/**
 * The magazine cover layout (CoverPage.svelte), as a pure decision: given the
 * frozen page size and the paper's page count, how many columns the contents
 * grid uses, how much margin it keeps, and whether the grid must scroll
 * because the paper cannot fit.
 *
 * The cover is a page-sized leaf, so every number here is in page pixels.
 * The rule is fit-first: comfortable margins first, then shrunk margins,
 * then a scrollable grid with comfortable rows. The column count is a
 * variable, not a constant — the solver takes whatever width keeps the
 * thumbnails largest, up to a readable minimum.
 */

/** Margin tiers, page pixels. Comfort first; tight when the paper is long. */
const COMFORT = { pad: 38, gap: 16, foot: 38 };
const TIGHT = { pad: 18, gap: 10, foot: 24 };

/** The header block is content, not margin: masthead, number, rule, title. */
const HEAD = 190;
/** The id caption printed under each thumbnail frame, plus its gap. */
const CAPTION = 26;
/** Below this, a thumbnail is smaller than its own headline; scroll instead. */
const MIN_THUMB = 128;
/** In scroll mode, rows stay this wide — the grid scrolls, rows do not shrink. */
const MAX_THUMB = 300;

const COLUMNS_MIN = 1;
const COLUMNS_MAX = 6;

export interface CoverLayout {
  columns: number;
  rows: number;
  /** Side padding of the cover. */
  pad: number;
  /** Grid gap. */
  gap: number;
  /** Header block height. */
  head: number;
  /** Foot block height. */
  foot: number;
  /** Thumbnail frame width, page pixels. */
  thumbW: number;
  /** Fixed row height in scroll mode; 0 in fit mode (rows share the grid). */
  rowH: number;
  /** True when the grid scrolls because the paper cannot fit. */
  scroll: boolean;
}

/** The largest thumbnail a (columns × rows) arrangement can hold. */
function thumbFor(
	pageW: number,
	pageH: number,
	columns: number,
	pageCount: number,
	margin: { pad: number; gap: number; foot: number },
): number {
	const rows = Math.max(1, Math.ceil(pageCount / columns));
	const innerH = pageH - HEAD - margin.foot;
	const cellW = (pageW - margin.pad * 2 - margin.gap * (columns - 1)) / columns;
	const cellH = (innerH - margin.gap * (rows - 1)) / rows;
	return Math.max(0, Math.min(cellW, (cellH - CAPTION) * (pageW / pageH)));
}

export function coverLayout(pageW: number, pageH: number, pageCount: number): CoverLayout {
	const n = Math.max(1, pageCount);
	let best = { c: COLUMNS_MIN, thumb: 0, margin: COMFORT };
	for (const margin of [COMFORT, TIGHT]) {
		for (let c = COLUMNS_MIN; c <= COLUMNS_MAX; c++) {
			const thumb = thumbFor(pageW, pageH, c, n, margin);
			// Strictly greater keeps the fewer-column layout on ties, so the
			// cover stays wide instead of packing narrow columns.
			if (thumb > best.thumb) best = { c, thumb, margin };
		}
		if (best.thumb >= MIN_THUMB) {
			return {
				columns: best.c,
				rows: Math.max(1, Math.ceil(n / best.c)),
				pad: best.margin.pad,
				gap: best.margin.gap,
				head: HEAD,
				foot: best.margin.foot,
				thumbW: best.thumb,
				rowH: 0,
				scroll: false
			};
		}
	}

	// The paper does not fit even with tight margins, so the grid scrolls.
	// Keep comfortable margins and the fewest columns whose cells are a
	// comfortable width, so every row stays large and the scroll is short.
	const margin = COMFORT;
	let c = COLUMNS_MAX;
	for (let k = COLUMNS_MIN; k <= COLUMNS_MAX; k++) {
		const cellW = (pageW - margin.pad * 2 - margin.gap * (k - 1)) / k;
		if (cellW <= MAX_THUMB) {
			c = k;
			break;
		}
	}
	const thumbW = Math.min(
		(pageW - margin.pad * 2 - margin.gap * (c - 1)) / c,
		MAX_THUMB
	);
	return {
		columns: c,
		rows: Math.max(1, Math.ceil(n / c)),
		pad: margin.pad,
		gap: margin.gap,
		head: HEAD,
		foot: margin.foot,
		thumbW,
		rowH: thumbW / (pageW / pageH) + CAPTION,
		scroll: true
	};
}
