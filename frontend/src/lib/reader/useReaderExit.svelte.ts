/**
 * Leaving the reader, and the one thing that must not happen twice.
 *
 * Backing out uses the paper's own language for going back: the horizontal
 * scroll that takes the newspaper to its prior page (dir -1) leaves the story,
 * as do the left arrow, Esc, the back arrow and the browser's back button. The
 * story itself never slides — reading view is meant to be still — so a vertical
 * wheel scrolls the article as usual and only a horizontal run is read as a move.
 *
 * The order of "close, then pop" and the `closed` fence live here because the
 * browser's back button and the reader's own controls arrive through different
 * doors and must agree on which one owns the history entry. Two owners would
 * walk the reader back into a page the router had already left.
 */
import { untrack } from 'svelte';
import { goto } from '$app/navigation';
import { page } from '$app/state';
import { axisOfDelta, feedRun, TURN_TRAVEL, type GestureRun } from './gestures';

/** How long a wheel run keeps its momentum before it counts as spent. */
const QUIET_MS = 200;

export interface ReaderExit {
	/** Close the reader and consume the history entry it pushed. */
	closeAndPop: () => void;
	/** The surface's wheel handler: a horizontal run leaves, a vertical one reads. */
	onWheel: (event: WheelEvent) => void;
}

export function useReaderExit(opts: {
	onClose: () => void;
	/**
	 * The wheel run that leaves the story is the paper's own prior-page run, and
	 * its momentum tail is still in flight. The host mutes its wheel input until
	 * that tail is spent, so the same flick cannot turn a page behind the closing
	 * reader.
	 */
	onWheelBack?: () => void;
}): ReaderExit {
	const { onClose, onWheelBack } = opts;
	let wheelRun: GestureRun | null = null;
	let quietTimer: ReturnType<typeof setTimeout> | undefined;
	let closed = false;

	/**
	 * Opening pushes one history entry (preserving the router's own state); a
	 * pop consumes it and closes, while an in-app close (arrow, Esc, swipe) pops
	 * the entry itself, so the next back leaves the page instead of walking a
	 * no-op step.
	 */
	function close() {
		if (closed) return;
		closed = true;
		onClose();
	}

	function closeAndPop() {
		close();
		history.back();
	}

	function onPopstate() {
		close();
	}

	function onWheel(event: WheelEvent) {
		// A vertical wheel belongs to the story's own scrolling.
		if (Math.abs(event.deltaX) <= Math.abs(event.deltaY)) return;
		const delta = axisOfDelta(event.deltaX, event.deltaY);
		if (!delta) return;
		event.preventDefault();
		const result = feedRun(wheelRun, delta.axis, delta.dir, delta.amount, false, TURN_TRAVEL);
		wheelRun = result.run;
		// Every event in the run resets the quiet timer, so a momentum tail
		// stays part of the same run and cannot fire a second exit.
		clearTimeout(quietTimer);
		quietTimer = setTimeout(() => (wheelRun = null), QUIET_MS);
		// dir -1 is the prior page in the paper, so here it is the prior view.
		if (result.phase === 'turn' && delta.dir === -1) {
			onWheelBack?.();
			closeAndPop();
		}
	}

	$effect(() => {
		const state = untrack(() => ({ ...page.state }));
		void goto(location.href, { state, shallow: true });
		window.addEventListener('popstate', onPopstate);
		return () => window.removeEventListener('popstate', onPopstate);
	});

	return { closeAndPop, onWheel };
}
