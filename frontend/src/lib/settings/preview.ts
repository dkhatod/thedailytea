/**
 * One owner for the drawn preview (ADR-0043; TASK-DK0104).
 *
 * A preview is a real compose, so the surface must not ask for one per
 * keystroke, must not queue them, and must not let a slow answer overwrite a
 * newer drawing. This module holds that policy and nothing else: no Svelte, no
 * fetch. The caller supplies `send`, which is the only thing that talks to the
 * network, so the rules are unit-tested with fake timers.
 *
 * Three rules:
 * 1. Coalesce: a burst of edits becomes one request, fired after `delay`.
 * 2. Cancel: a new draft aborts the request in flight; a stale answer is
 *    dropped even if the transport could not abort it.
 * 3. Keep the last good drawing. A failure or a slow compose leaves what is on
 *    screen and says why, instead of emptying the panel (the design's budget,
 *    `docs/looks-and-arrangement-design.md` §13).
 */
import type { Edition } from '../layout/types';
import type { EditionDetailDto } from '../api/editions';
import { toEdition } from '../layout/adapt';

/** How long a draft must sit still before it is worth a compose. */
export const PREVIEW_DELAY_MS = 400;

/**
 * The budget from the design doc. Past it the drawing is still shown, with a
 * note, so the reader is not surprised by a page that took a second and a half.
 */
export const PREVIEW_BUDGET_MS = 1500;

export type PreviewStatus = 'idle' | 'waiting' | 'composing' | 'ready' | 'slow' | 'failed';

export interface PreviewState {
	status: PreviewStatus;
	/** The last edition the composer returned, kept across failures. */
	edition: Edition | null;
	/** How long the last compose took, in milliseconds. */
	ms: number | null;
	/** Why the last request failed, or why the drawing is old. */
	message: string | null;
}

export type PreviewAnswer =
	| { ok: true; detail: EditionDetailDto; ms?: number }
	| { ok: false; message: string; aborted?: boolean };

export interface PreviewOptions {
	/** Ask the server to compose this draft and answer with the edition. */
	send: (layout: unknown, signal: AbortSignal) => Promise<PreviewAnswer>;
	/** Called on every change of the state the surface draws. */
	onstate: (state: PreviewState) => void;
	/** The paper's name, so the drawn edition is named like the paper. */
	paperName?: string;
	/** The owner's timezone, for the drawn dateline. */
	timezone?: string;
	delay?: number;
	budget?: number;
}

export interface Preview {
	/** The draft changed: compose it once it sits still. */
	edit(layout: unknown): void;
	/** Compose now, without waiting: first open, or a deliberate refresh. */
	now(layout: unknown): void;
	/** Drop the timer and the request in flight. */
	dispose(): void;
}

export function createPreview(options: PreviewOptions): Preview {
	const delay = options.delay ?? PREVIEW_DELAY_MS;
	const budget = options.budget ?? PREVIEW_BUDGET_MS;
	let timer: ReturnType<typeof setTimeout> | null = null;
	let inFlight: AbortController | null = null;
	/** The draft the newest request was made for, as a string. */
	let wanted: string | null = null;
	/** The draft the last successful answer was made for. */
	let drawn: string | null = null;
	let state: PreviewState = {
		status: 'idle',
		edition: null,
		ms: null,
		message: null
	};

	const publish = (next: Partial<PreviewState>) => {
		state = { ...state, ...next };
		options.onstate(state);
	};

	const clearTimer = () => {
		if (timer === null) return;
		clearTimeout(timer);
		timer = null;
	};

	const compose = async (layout: unknown) => {
		clearTimer();
		const key = JSON.stringify(layout);
		wanted = key;
		// The same draft that is already drawn costs nothing.
		if (key === drawn && state.edition) {
			publish({ status: state.ms !== null && state.ms > budget ? 'slow' : 'ready', message: null });
			return;
		}
		inFlight?.abort();
		const controller = new AbortController();
		inFlight = controller;
		publish({ status: 'composing' });

		const started = Date.now();
		let answer: PreviewAnswer;
		try {
			answer = await options.send(layout, controller.signal);
		} catch (error) {
			answer = { ok: false, message: error instanceof Error ? error.message : 'Preview unavailable.' };
		}
		// A newer draft owns the panel now: its answer is the one that matters.
		if (controller.signal.aborted || wanted !== key) return;
		inFlight = null;

		if (!answer.ok) {
			if (answer.aborted) return;
			publish({ status: 'failed', message: answer.message });
			return;
		}
		const ms = answer.ms ?? Date.now() - started;
		drawn = key;
		publish({
			status: ms > budget ? 'slow' : 'ready',
			edition: toEdition(answer.detail, {
				paperName: options.paperName,
				timezone: options.timezone
			}),
			ms,
			message:
				ms > budget
					? 'This page takes a moment to compose. The drawing below is the one it just finished.'
					: null
		});
	};

	return {
		edit(layout: unknown) {
			clearTimer();
			// Waiting is a state the surface can show: the drawing on screen is
			// one edit behind, and saying so is cheaper than animating.
			if (JSON.stringify(layout) !== drawn) publish({ status: 'waiting', message: null });
			timer = setTimeout(() => void compose(layout), delay);
		},
		now(layout: unknown) {
			void compose(layout);
		},
		dispose() {
			clearTimer();
			inFlight?.abort();
			inFlight = null;
		}
	};
}
