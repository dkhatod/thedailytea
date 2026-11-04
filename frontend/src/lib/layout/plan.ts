/**
 * Turns an edition into rows of sections (layout-and-rendering.md §2).
 *
 * Pure, no I/O, so the grid rules are unit-tested rather than eyeballed.
 *
 * Rules from the docs:
 *  - 12-column flow grid; sections sit in layout order.
 *  - Consecutive sections whose spans fit share a row (8 + 4 does, 8 + 8 wraps).
 *  - No dense packing, no positioning: reading order is layout order.
 *  - An empty section collapses, unless it has its own message.
 *
 * "Limited" format (a proposal, not in the docs): when the edition is partial,
 * or sections collapsed and one or two remain, render a single narrow column
 * so nothing floats in a third of the page.
 */
import type {
	CutCounts,
	Edition,
	EditionItem,
	LayoutSection,
	SectionStyle,
	SourceNotice
} from './types';

export const GRID_COLUMNS = 12;

const STYLES: readonly SectionStyle[] = ['lead', 'list', 'grid', 'compact'];

export interface PlacedSection {
	key: string;
	title: string;
	style: SectionStyle;
	/** Columns on the 12-column grid, after any reflow. */
	span: number;
	items: EditionItem[];
	/** Sources in this section that did not answer. */
	notices: SourceNotice[];
	/** Set when the section has no items but carries its own message. */
	message: string | null;
}

export type PageFormat = 'full' | 'limited' | 'quiet';

export interface PagePlan {
	format: PageFormat;
	/** One plain factual line under the masthead, or null. */
	notice: string | null;
	rows: PlacedSection[][];
	/** A narrow, single-column sheet. */
	narrow: boolean;
	itemCount: number;
	sourceCount: number;
}

export const PARTIAL_NOTICE = 'Some sources were unavailable for this edition.';

export function clampSpan(span: number): number {
	if (!Number.isFinite(span)) return GRID_COLUMNS;
	return Math.min(GRID_COLUMNS, Math.max(1, Math.round(span)));
}

/** Unknown styles fall back to `list` (layout-and-rendering.md §2). */
export function normalizeStyle(style: string): SectionStyle {
	return (STYLES as readonly string[]).includes(style) ? (style as SectionStyle) : 'list';
}

/** Group consecutive sections into rows whose spans sum to at most 12. */
export function packRows<T extends { span: number }>(sections: T[]): T[][] {
	const rows: T[][] = [];
	let current: T[] = [];
	let used = 0;
	for (const section of sections) {
		const span = clampSpan(section.span);
		if (current.length > 0 && used + span > GRID_COLUMNS) {
			rows.push(current);
			current = [];
			used = 0;
		}
		current.push(section);
		used += span;
	}
	if (current.length > 0) rows.push(current);
	return rows;
}

function itemsFor(edition: Edition, section: LayoutSection): EditionItem[] {
	return edition.items
		.filter((item) => item.sectionKey === section.key)
		.sort((a, b) => a.position - b.position);
}

export function buildPagePlan(edition: Edition): PagePlan {
	const itemCount = edition.items.length;
	const sourceCount = new Set(edition.items.map((item) => item.source)).size;

	// An edition with nothing new says so plainly (composition.md §10).
	if (itemCount === 0) {
		return { format: 'quiet', notice: null, rows: [], narrow: false, itemCount, sourceCount };
	}

	const placed: PlacedSection[] = [];
	for (const section of edition.layout.sections) {
		const items = itemsFor(edition, section);
		const notices = (edition.notices ?? []).filter((n) => n.sectionKey === section.key);
		if (items.length === 0 && notices.length === 0 && !section.empty) continue; // collapses
		placed.push({
			key: section.key,
			title: section.title,
			style: normalizeStyle(section.style),
			span: clampSpan(section.span),
			items,
			notices,
			message: items.length === 0 && notices.length === 0 ? (section.empty ?? null) : null
		});
	}

	const collapsed = edition.layout.sections.length - placed.length;
	const partial = edition.status === 'partial';
	const limited = partial || (collapsed > 0 && placed.length <= 2);
	const notice = partial ? PARTIAL_NOTICE : null;

	if (limited) {
		// A single centred column: the first section leads, the rest stack.
		const column = placed.map((section, index) => ({
			...section,
			span: GRID_COLUMNS,
			style: index === 0 ? ('lead' as const) : ('list' as const)
		}));
		return {
			format: 'limited',
			notice,
			rows: column.map((section) => [section]),
			narrow: true,
			itemCount,
			sourceCount
		};
	}

	const rows = packRows(placed);
	if (collapsed > 0) {
		// A row left holding one section would leave empty columns beside it.
		for (const row of rows) {
			if (row.length === 1) row[0] = { ...row[0], span: GRID_COLUMNS };
		}
	}
	return { format: 'full', notice, rows, narrow: false, itemCount, sourceCount };
}

/**
 * Tailwind only emits classes it can see as whole strings, so the twelve span
 * classes are written out rather than built from a number.
 */
const SPAN_CLASSES: Record<number, string> = {
	1: 'min-[720px]:col-span-1',
	2: 'min-[720px]:col-span-2',
	3: 'min-[720px]:col-span-3',
	4: 'min-[720px]:col-span-4',
	5: 'min-[720px]:col-span-5',
	6: 'min-[720px]:col-span-6',
	7: 'min-[720px]:col-span-7',
	8: 'min-[720px]:col-span-8',
	9: 'min-[720px]:col-span-9',
	10: 'min-[720px]:col-span-10',
	11: 'min-[720px]:col-span-11',
	12: 'min-[720px]:col-span-12'
};

export function spanClass(span: number): string {
	return SPAN_CLASSES[clampSpan(span)];
}

/**
 * Column count for a `grid` section, from how many cells it holds. Literal
 * class strings, for the same reason as the span classes.
 */
export function gridColumnsClass(cells: number): string {
	if (cells <= 1) return '';
	if (cells === 2) return '@xl:grid-cols-2';
	if (cells === 3) return '@xl:grid-cols-3';
	return '@xl:grid-cols-2 @4xl:grid-cols-4';
}

export interface SourceSummary {
	/** The platform when known ("Substack"), otherwise the source's own name. */
	name: string;
	sources: number;
	items: number;
}

/** "Sources this morning": items grouped by platform, in first-appearance order. */
export function summariseSources(items: EditionItem[]): SourceSummary[] {
	const groups = new Map<string, { sources: Set<string>; items: number }>();
	for (const item of items) {
		const name = item.platform ?? item.source;
		const group = groups.get(name) ?? { sources: new Set<string>(), items: 0 };
		group.sources.add(item.source);
		group.items += 1;
		groups.set(name, group);
	}
	return [...groups].map(([name, group]) => ({
		name,
		sources: group.sources.size,
		items: group.items
	}));
}

/** The URL fragment that zooms into one story (`#story-front-0`). */
export function storyId(item: Pick<EditionItem, 'sectionKey' | 'position'>): string {
	return `story-${item.sectionKey}-${item.position}`;
}

/** Section letters for the printed sheets: A, B, C, ... (A1, B1, C1 in the nav). */
export function sheetLetter(index: number): string {
	const letters = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
	return letters[index % letters.length];
}

/** "From Substack · 3 stories": only what the section's data actually says. */
export function sectionMeta(section: Pick<PlacedSection, 'items'>): string {
	const platforms = [
		...new Set(section.items.map((item) => item.platform).filter((p): p is string => !!p))
	];
	const count = section.items.length;
	return [
		platforms.length > 0 ? `From ${platforms.join(', ')}` : null,
		count > 0 ? `${count} ${count === 1 ? 'story' : 'stories'}` : null
	]
		.filter(Boolean)
		.join(' · ');
}

/** Each page is two columns wide: few, wide columns, never narrow strips. */
export const PAGE_COLUMNS = 2;

/**
 * How wide each story is, from how many there are, so every row closes: an
 * odd count opens with one story across the whole page (a feature), then the
 * rest sit two to a row.
 */
export function storySpans(count: number): number[] {
	if (count <= 0) return [];
	if (count % 2 === 1) return [2, ...Array.from({ length: count - 1 }, () => 1)];
	return Array.from({ length: count }, () => 1);
}

/** The anchor id of a sheet: "A1" stays "A1"; "Back page" has no space in its id. */
export function pageIdFor(label: string): string {
	return `page-${label.replace(/\s+/g, '-')}`;
}

/**
 * Which of the two page columns each sheet goes in. Sheets keep their order
 * (A1, B1, C1...), and each goes under whichever column is currently shorter,
 * so a long page never holds up the next one. A tie goes to the left.
 */
export function assignColumns(heights: number[]): number[] {
	const used = [0, 0];
	return heights.map((height) => {
		const column = used[1] < used[0] ? 1 : 0;
		used[column] += height;
		return column;
	});
}


/**
 * One honest sentence on why an edition is thin, or null when nothing was cut.
 *
 * The composer cuts items with a structured reason (composition.md). Saying so
 * on the page is the transparency principle: a short paper must explain itself
 * rather than look broken. Pure, so the wording is tested.
 */
export function describeCuts(printed: number, cuts: CutCounts | undefined): string | null {
	if (!cuts || cuts.total === 0) return null;
	const pool = printed + cuts.total;
	const parts: string[] = [];
	if (cuts.seen > 0) {
		parts.push(`${cuts.seen} ${cuts.seen === 1 ? 'was' : 'were'} already in an earlier edition`);
	}
	if (cuts.window > 0) parts.push(`${cuts.window} fell outside the window`);
	const other = cuts.total - cuts.seen - cuts.window;
	if (other > 0) parts.push(`${other} lost to a cap or a duplicate`);
	return `This edition printed ${printed} of ${pool} items in the pool. ${parts.join('; ')}.`;
}
