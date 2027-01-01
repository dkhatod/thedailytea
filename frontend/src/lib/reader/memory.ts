/**
 * The browser's measure of one reading (ADR-0096 amendment 1 §2, §12 phase 2).
 *
 * Four facts the reader's own model already holds, as pure functions: how far the piece was
 * read, when that earns a write, which items the page on screen carries, and when leaving is a
 * pass. Nothing here touches the DOM, the network or Svelte, so the sampling bound is a unit
 * test rather than a hope.
 *
 * The constants are fixed, not settings: none of them changes an outcome the reader could
 * explain in one sentence. `PAGE_DWELL_MS` was answered 3000 ms by the manager (amendment 1
 * "Answers" Q3), which overrides the 1500 ms in the signal table.
 */
import type { ReaderPagePlan } from '../curated/page-plan';
import { planPageOf } from '../curated/reader';
import { spreadKeys, type ReaderGeom } from './readerModel';

/** The decile the reader must reach before another depth write is worth a statement. */
export const DEPTH_STEP_BP = 1000;

/** How long a page must stay on screen, continuously, before its items count as seen. */
export const PAGE_DWELL_MS = 3000;

/** Leaving an article inside this window is a pass, whatever depth it reached. */
export const QUICK_LEAVE_MS = 10000;

/** The whole of an article, in basis points. */
const FULL_BP = 10000;

/**
 * How far the article was read, as a share of its scrollable length: at the top the reader has
 * already seen one screenful, so the measure includes the visible height.
 */
export function depthBp(scrollTop: number, clientHeight: number, scrollHeight: number): number {
	const share = Math.round((FULL_BP * (scrollTop + clientHeight)) / Math.max(1, scrollHeight));
	return Math.min(FULL_BP, Math.max(0, share));
}

/**
 * The depth to send, or `null` when the reader has not crossed into a new decile.
 *
 * The last sent value is held by the visit, so ten deciles cost ten writes; a scroll event per
 * frame would still cost ten. Closing the article is a separate send, so a reader who stops at
 * 9400 reports 9400 rather than the 9000 the decile alone would state.
 */
export function nextDepthStep(deepest: number, sent: number): number | null {
	if (deepest <= sent) return null;
	const decile = Math.floor(deepest / DEPTH_STEP_BP);
	return decile > Math.floor(sent / DEPTH_STEP_BP) ? deepest : null;
}

/** True when the reader left the article so soon that the visit is a pass, not a reading. */
export function quickLeave(openedAt: number, now: number): boolean {
	return now - openedAt < QUICK_LEAVE_MS;
}

/**
 * The items the page or spread on screen carries: `spreadKeys` states which pages the camera
 * shows (two on the A4 spread, one on the phone), and the plan's own `refs` state which items
 * each page prints. A legacy edition has no plan, so it has no page pass — its opens and depth
 * still record, because those need no plan (amendment 1 §14).
 */
export function seenItemIds(
	geom: ReaderGeom,
	gi: number,
	plan: ReaderPagePlan | null
): string[] {
	if (!plan) return [];
	const ids = new Set<string>();
	for (const key of spreadKeys(geom, gi)) {
		const page = planPageOf(plan, key);
		if (!page?.refs) continue;
		for (const [itemId, n] of Object.entries(page.refs)) {
			if (n === page.n) ids.add(itemId);
		}
	}
	return [...ids];
}

/**
 * The dwell timer for the page on screen: one page display, one timer.
 *
 * `watch` restarts the clock whenever the group changes, so a reader who turns the page at 2.9
 * seconds passes nothing; `clear` runs when the reader leaves the paper. The component owns the
 * effect, this owns the rule, so the rule is testable with fake timers.
 */
export class PageDwell {
	private timer: ReturnType<typeof setTimeout> | null = null;

	constructor(private readonly due: (items: string[]) => void) {}

	watch(items: string[]): void {
		this.clear();
		if (!items.length) return;
		this.timer = setTimeout(() => this.due(items), PAGE_DWELL_MS);
	}

	clear(): void {
		if (this.timer !== null) clearTimeout(this.timer);
		this.timer = null;
	}
}
