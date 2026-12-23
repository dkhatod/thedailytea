/**
 * The page plan in the reader: its pages as sheets the camera can frame, and its
 * frame's box (ADR-0089 §7).
 *
 * The camera asks a page for a key, a count and a size and never reads an item
 * (scout map, step5-plan §5). A curated page is drawn from the plan, so it has no
 * placements and no sections: this module gives it the same small shape the camera
 * already consumes, and nothing here measures type or decides geometry.
 */
import type { DrawnPage } from '../layout/page';
import { frameOf, type Frame, type ReaderPagePlan } from '../curated/page-plan';

/**
 * One sheet per plan page, in the order the plan prints them.
 *
 * The key is `P<n>`, which groups nothing and joins nothing: the plan states the
 * order, so a key is only ever compared with itself (`groups.ts` joins keys).
 */
export function planPages(plan: ReaderPagePlan): DrawnPage[] {
	return plan.pages.map((page) => ({
		key: planKeyOfPage(page.n),
		// A plan page belongs to no legacy section. The running head is drawn by the
		// page plan's own primitives, so an empty key here prints nothing.
		sectionKey: '',
		items: [],
		mastheadRows: 0,
		sectionStart: false
	}));
}

/** The box a plan's pages are drawn in: its frame, at 96 dpi. */
export function planFrame(plan: ReaderPagePlan): Frame {
	return frameOf(plan);
}

/** The page a sheet key names, from the key this module minted (`P<n>`). */
export function planPageOf(plan: ReaderPagePlan, key: string) {
	const n = Number(key.slice(1));
	return plan.pages.find((page) => page.n === n) ?? null;
}

/**
 * The sheet key a page number mints.
 *
 * The plan states the page a contents row points at by its own number, and the camera frames
 * pages by key. This is the one place the two meet, so the key's format is stated once.
 */
export function planKeyOfPage(n: number): string {
	return `P${n}`;
}
