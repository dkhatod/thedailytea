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
import type { HeldBack } from './paywall';

/** How long a draft must sit still before it is worth a compose. */
export const PREVIEW_DELAY_MS = 400;

/**
 * The budget from the design doc. Past it the drawing is still shown, with a
 * note, so the reader is not surprised by a page that took a second and a half.
 */
export const PREVIEW_BUDGET_MS = 1500;

export type PreviewStatus = 'idle' | 'waiting' | 'composing' | 'ready' | 'slow' | 'failed';

/**
 * The two questions a preview answers (ADR-0047).
 *
 * `today` is the paper the next edition would print. `fullest` is each section
 * with the window and the seen set off, so the reader sees the shape instead of
 * the day's harvest. Both are real composes of real items; the caps never move.
 */
/**
 * The questions the drawing answers (ADR-0047).
 *
 * `today` is the paper as the next edition prints it. `fullest` turns the window
 * and the seen set off, and shows the allowance a section has not spent.
 * `sketch` composes the shape with sample type, so a section the sources cannot
 * fill can still be judged — and, on the paper that prints, nothing leaks: the
 * preview writes nothing and a compose never asks for it.
 */
export type PreviewMode = 'today' | 'fullest' | 'sketch';

/** What one section may spend, spent, and had to choose from. */
export interface SectionFill {
	sectionKey: string;
	title: string;
	/** `null` for "as needed": the section may take the rest of the paper. */
	allowance: number | null;
	used: number;
	/**
	 * The letter the section starts at, or `null` when it printed nothing. The
	 * composer derives it after the page is solved (ADR-0047), so it is the same
	 * letter the paper prints — never a guess from the section's order.
	 */
	startsOn: string | null;
	placed: number;
	available: number;
	quiet: boolean;
	/**
	 * Posts this section's own rules reached and the paper refused, by source
	 * (ADR-0070). Absent from an older answer, and from a section that refused
	 * nothing.
	 */
	heldBack?: HeldBack[];
}

export interface PreviewState {
	status: PreviewStatus;
	/** Which question the drawing answers. */
	mode: PreviewMode;
	/**
	 * Which section the question is about. Every question but \`today\` is about
	 * one section: the rest of the paper prints what it prints, so a section with
	 * no length cannot drag the drawing into the page ceiling (TASK-DK0180).
	 */
	section: string | null;
	/** The last edition the composer returned, kept across failures. */
	edition: Edition | null;
	/** The fill reading that came with it, per section. */
	fill: SectionFill[];
	/**
	 * The paper's page ceiling, and how many stories a shape had to leave off its
	 * last page. A sketch stops there instead of being refused: the answer to
	 * "how full could this be" may honestly be "fuller than the paper".
	 */
	pageCeiling: number | null;
	ceilingCuts: number;
	/**
	 * Why the draft is empty, from the composer's own counts. An item that already
	 * printed is cut as *seen*, not as old: telling a reader to widen the look-back
	 * sends them to a setting that cannot bring it back.
	 */
	cutSeen: number;
	cutWindow: number;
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
	send: (
		layout: unknown,
		mode: PreviewMode,
		section: string | null,
		signal: AbortSignal
	) => Promise<PreviewAnswer>;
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
	/** The draft changed: compose it once it sits still, in the current mode. */
	edit(layout: unknown): void;
	/** Compose now, without waiting: first open, or a deliberate refresh. */
	now(layout: unknown): void;
	/** Ask a question about a section. A drawing already made for it is reused. */
	show(mode: PreviewMode, layout: unknown, section?: string | null): void;
	/** Drop the timer and the request in flight. */
	dispose(): void;
}

/** The fill reading the API sent, or none when an older one sent none. */
function fillOf(detail: EditionDetailDto): SectionFill[] {
	const raw = (detail as { fill?: unknown }).fill;
	if (!Array.isArray(raw)) return [];
	return raw.flatMap((entry) => {
		if (!entry || typeof entry !== 'object') return [];
		const row = entry as Record<string, unknown>;
		const key = row.section_key;
		if (typeof key !== 'string') return [];
		const count = (value: unknown) => (typeof value === 'number' ? value : 0);
		return [
			{
				sectionKey: key,
				title: typeof row.title === 'string' ? row.title : key,
				allowance: typeof row.pages_allowance === 'number' ? row.pages_allowance : null,
				used: count(row.pages_used),
				startsOn: typeof row.starts_on === 'string' ? row.starts_on : null,
				placed: count(row.items_placed),
				available: count(row.items_available),
				quiet: row.quiet === true,
				heldBack: heldBackOf(row.held_back)
			}
		];
	});
}

/** The refused posts the API sent for this section, or none. */
function heldBackOf(raw: unknown): HeldBack[] {
	if (!Array.isArray(raw)) return [];
	return raw.flatMap((entry) => {
		if (!entry || typeof entry !== 'object') return [];
		const row = entry as Record<string, unknown>;
		const source = row.source;
		if (typeof source !== 'string' || source === '') return [];
		const count = (value: unknown) => (typeof value === 'number' ? value : 0);
		return [
			{
				source,
				name: typeof row.name === 'string' ? row.name : source,
				paid: count(row.paid),
				unverified: count(row.unverified)
			}
		];
	});
}

export function createPreview(options: PreviewOptions): Preview {
	const delay = options.delay ?? PREVIEW_DELAY_MS;
	const budget = options.budget ?? PREVIEW_BUDGET_MS;
	let timer: ReturnType<typeof setTimeout> | null = null;
	let inFlight: AbortController | null = null;
	/** The question the newest request was made for: mode plus draft. */
	let wanted: string | null = null;
	/**
	 * Every drawing already made, by question. Switching tabs must not re-compose
	 * a page the reader has just seen, and the two modes are two different
	 * questions about the same draft, so both are kept.
	 */
	const drawings = new Map<
		string,
		{
			edition: Edition;
			fill: SectionFill[];
			ceilingCuts: number;
			pageCeiling: number | null;
			cutSeen: number;
			cutWindow: number;
			ms: number;
		}
	>();
	let state: PreviewState = {
		status: 'idle',
		mode: 'today',
		section: null,
		edition: null,
		fill: [],
		pageCeiling: null,
		ceilingCuts: 0,
		cutSeen: 0,
		cutWindow: 0,
		ms: null,
		message: null
	};

	const question = (layout: unknown, mode: PreviewMode, section: string | null) =>
		`${mode}:${section ?? ''}:${JSON.stringify(layout)}`;

	const publish = (next: Partial<PreviewState>) => {
		state = { ...state, ...next };
		options.onstate(state);
	};

	const clearTimer = () => {
		if (timer === null) return;
		clearTimeout(timer);
		timer = null;
	};

	const showKnown = (key: string, mode: PreviewMode, section: string | null): boolean => {
		const known = drawings.get(key);
		if (!known) return false;
		publish({
			status: known.ms > budget ? 'slow' : 'ready',
			mode,
			section,
			edition: known.edition,
			fill: known.fill,
			pageCeiling: known.pageCeiling,
			ceilingCuts: known.ceilingCuts,
			cutSeen: known.cutSeen,
			cutWindow: known.cutWindow,
			ms: known.ms,
			message: null
		});
		return true;
	};

	const compose = async (layout: unknown, mode: PreviewMode, section: string | null) => {
		clearTimer();
		const key = question(layout, mode, section);
		wanted = key;
		// A drawing already made for this exact question costs nothing.
		if (showKnown(key, mode, section)) return;
		inFlight?.abort();
		const controller = new AbortController();
		inFlight = controller;
		publish({ status: 'composing', mode, section });

		const started = Date.now();
		let answer: PreviewAnswer;
		try {
			answer = await options.send(layout, mode, section, controller.signal);
		} catch (error) {
			answer = { ok: false, message: error instanceof Error ? error.message : 'Preview unavailable.' };
		}
		// A newer question owns the panel now: its answer is the one that matters.
		if (controller.signal.aborted || wanted !== key) return;
		inFlight = null;

		if (!answer.ok) {
			if (answer.aborted) return;
			publish({ status: 'failed', message: answer.message });
			return;
		}
		const ms = answer.ms ?? Date.now() - started;
		const edition = toEdition(answer.detail, {
			paperName: options.paperName,
			timezone: options.timezone
		});
		const fill = fillOf(answer.detail);
		const detail = answer.detail as {
			page_ceiling?: unknown;
			ceiling_cuts?: unknown;
			cut_seen_count?: unknown;
			cut_window_count?: unknown;
		};
		const pageCeiling = typeof detail.page_ceiling === 'number' ? detail.page_ceiling : null;
		const ceilingCuts = typeof detail.ceiling_cuts === 'number' ? detail.ceiling_cuts : 0;
		const cutSeen = typeof detail.cut_seen_count === 'number' ? detail.cut_seen_count : 0;
		const cutWindow = typeof detail.cut_window_count === 'number' ? detail.cut_window_count : 0;
		drawings.set(key, { edition, fill, ceilingCuts, pageCeiling, cutSeen, cutWindow, ms });
		publish({
			status: ms > budget ? 'slow' : 'ready',
			mode,
			section,
			edition,
			fill,
			pageCeiling,
			ceilingCuts,
			cutSeen,
			cutWindow,
			ms,
			message: null
		});
	};

	return {
		edit(layout: unknown) {
			clearTimer();
			// Waiting is a state the surface can show: the drawing on screen is
			// one edit behind, and saying so is cheaper than animating.
			if (!drawings.has(question(layout, state.mode, state.section))) {
				publish({ status: 'waiting', message: null });
			}
			timer = setTimeout(() => void compose(layout, state.mode, state.section), delay);
		},
		now(layout: unknown) {
			void compose(layout, state.mode, state.section);
		},
		show(mode: PreviewMode, layout: unknown, section: string | null = null) {
			// The same question costs nothing, and an answer already drawn for this
			// draft and section is shown at once: a switch must never look like a
			// new compose.
			if (mode === state.mode && section === state.section) return;
			if (showKnown(question(layout, mode, section), mode, section)) return;
			void compose(layout, mode, section);
		},
		dispose() {
			clearTimer();
			inFlight?.abort();
			inFlight = null;
		}
	};
}
