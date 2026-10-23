/**
 * Input runs (docs/reader-rebuild-design.md (Camera and movement)).
 *
 * A gesture is a run of events that ends when the input quiets, or a distinct
 * new wheel push follows a fading tail. A run may turn one page; the rule is
 * negative: a spent run must never turn a second page, however long its
 * momentum tail keeps arriving. Pure, so the two defects that shipped while
 * this was inline state — a tail split into a fresh run, and a run that armed
 * but never ended — are testable without a browser.
 */

export type Axis = 'x' | 'y';
export type Direction = -1 | 1;

export const QUIET_MS = 220;
/** How much travel commits a wheel/trackpad turn at fitted scale. */
export const TURN_TRAVEL = 96;
/** A drag must travel this far before it means a page turn. */
export const DRAG_TRAVEL = 72;
/** The content follows the gesture, but never further than this share of the stage. */
export const PULL_LIMIT = 0.34;

export interface GestureRun {
	axis: Axis;
	dir: Direction;
	/** Absolute travel seen in this run. */
	travel: number;
	/** True once this run has turned, or refused to turn, one page. */
	spent: boolean;
	/** True when the run began with the content already against that edge. */
	startedAtEdge: boolean;
	/** Largest single wheel event in this run, for detecting a later push. */
	peak: number;
	/** Smallest event after the turn faded; Infinity until it has faded. */
	tailLow: number;
}

export type RunPhase = 'pull' | 'turn' | 'spent';

export interface RunStep {
	run: GestureRun;
	phase: RunPhase;
}

/** A fresh run, ready for its first event. */
export function startRun(axis: Axis, dir: Direction, startedAtEdge = false): GestureRun {
	return { axis, dir, travel: 0, spent: false, startedAtEdge, peak: 0, tailLow: Infinity };
}

/**
 * Feed one event into a run. A direction or axis change ends the old run's
 * chance to turn: it cannot be spent twice by a wobble.
 */
export function feedRun(
	previous: GestureRun | null,
	axis: Axis,
	dir: Direction,
	travel: number,
	startedAtEdge = false,
	threshold = TURN_TRAVEL
): RunStep {
	const run =
		!previous || previous.axis !== axis || previous.dir !== dir
			? startRun(axis, dir, startedAtEdge)
			: previous;
	if (run.spent) return { run, phase: 'spent' };
	const next: GestureRun = {
		...run,
		travel: run.travel + Math.abs(travel),
		peak: Math.max(run.peak, Math.abs(travel))
	};
	if (next.travel >= threshold) return { run: { ...next, spent: true }, phase: 'turn' };
	return { run: next, phase: 'pull' };
}

/**
 * WheelEvent has no portable momentum phase. A spent run stays spent until
 * quiet, or until its event size has faded and a distinct new push arrives.
 * A large, uninterrupted tail (or a small wobble) cannot rearm the turn.
 */
export function spentWheelPulse(run: GestureRun, amount: number): { run: GestureRun; fresh: boolean } {
	const size = Math.abs(amount);
	if (!size) return { run, fresh: false };
	if (run.tailLow < Infinity && size >= Math.max(24, run.tailLow * 2.5, run.peak * 0.65)) {
		return { run, fresh: true };
	}
	return {
		run: { ...run, tailLow: size <= run.peak * 0.5 ? Math.min(run.tailLow, size) : run.tailLow },
		fresh: false
	};
}

/** The displacement that follows the finger, capped at a share of the stage. */
export function pullFor(run: GestureRun, span: number, limit = PULL_LIMIT): number {
	const cap = span * limit;
	const pull = -run.dir * run.travel * 0.9;
	return Math.max(-cap, Math.min(cap, pull));
}

/** True when the pointer/finger travelled far enough on release to commit. */
export function dragCommits(dx: number, dy: number, threshold = DRAG_TRAVEL): Direction | null {
	const dominant = Math.abs(dx) >= Math.abs(dy) ? dx : dy;
	if (Math.abs(dominant) < threshold) return null;
	return dominant < 0 ? 1 : -1;
}

/**
 * The axis and direction a delta travels on. Wheel and drag differ on a tie:
 * a wheel's equal deltas travel the page downward, a drag's travel across.
 */
export function axisOfDelta(
	dx: number,
	dy: number,
	tie: Axis = 'y'
): { axis: Axis; amount: number; dir: Direction } | null {
	const axis: Axis =
		Math.abs(dx) > Math.abs(dy) ? 'x' : Math.abs(dx) < Math.abs(dy) ? 'y' : tie;
	const amount = axis === 'x' ? dx : dy;
	if (!amount) return null;
	return { axis, amount, dir: amount > 0 ? 1 : -1 };
}

/**
 * Edge arming: the first outward gesture at a magnified edge resists and names
 * the next page; a fresh one in the same direction turns it. Arming is cleared
 * by any pan, zoom, mode or page change, never by a timer.
 */
export interface EdgeIntent {
	axis: Axis;
	dir: Direction;
	page: number;
}

export function edgeArmed(intent: EdgeIntent | null, axis: Axis, dir: Direction, page: number): boolean {
	return intent !== null && intent.axis === axis && intent.dir === dir && intent.page === page;
}
