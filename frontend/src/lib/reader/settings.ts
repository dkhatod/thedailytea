/**
 * The reader's own settings (docs/reader-design.md §9, §13 slice R2).
 *
 * Pure: no storage, no DOM, no API. Slice R1 reads these from `localStorage` and
 * falls back to device defaults; slice R2 moves the same record into
 * `reader_prefs` and this module becomes the seam both sides share, so the two
 * cannot disagree about the allowed values.
 */

export type ReaderPace = 'paper' | 'magazine';
export type TurnStyle = 'none' | 'slide';
export type MotionMode = 'auto' | 'reduce';

export interface ReaderSettings {
	/** Paper shows the shelf as home; magazine never does (§4). */
	pace: ReaderPace;
	/** One page or two side by side. */
	pages: 1 | 2;
	/** Body size in px, on the ladder `MIN + k * STEP`. */
	textSize: number;
	/** The magazine page-turn animation. */
	turn: TurnStyle;
	/** `auto` follows `prefers-reduced-motion`; `reduce` forces stillness. */
	motion: MotionMode;
}

export const STORAGE_KEY = 'tdt-reader-settings-v1';

/** The composer's body size, and the only value on the ladder a reader starts at. */
export const DEFAULT_TEXT_SIZE = 17;
export const MIN_TEXT_SIZE = 14;
export const MAX_TEXT_SIZE = 26;
export const TEXT_STEP = 1.5;

/** Two pages need a screen that can hold them legibly (§9: a device fact). */
export const PAIR_MIN_WIDTH = 900;

export function defaultSettings(viewportWidth: number): ReaderSettings {
	return {
		pace: 'paper',
		pages: viewportWidth >= PAIR_MIN_WIDTH ? 2 : 1,
		textSize: DEFAULT_TEXT_SIZE,
		turn: 'slide',
		motion: 'auto'
	};
}

/** The nearest size on the ladder, clamped to the readable range. */
export function onLadder(size: number): number {
	const steps = Math.round((size - MIN_TEXT_SIZE) / TEXT_STEP);
	return clampSize(MIN_TEXT_SIZE + steps * TEXT_STEP);
}

/** One step up or down the ladder, never past either end. */
export function stepTextSize(size: number, direction: -1 | 1): number {
	const rounded = Number(onLadder(size).toFixed(1));
	return clampSize(Number((rounded + direction * TEXT_STEP).toFixed(1)));
}

function clampSize(size: number): number {
	return Number(Math.min(MAX_TEXT_SIZE, Math.max(MIN_TEXT_SIZE, size)).toFixed(1));
}

/**
 * The settings as `GET /v1/reader/prefs` returns them (ADR-0014). Snake case,
 * because the API is snake case; the reader keeps camel case.
 */
export interface ReaderPrefsPayload {
	pace: string;
	pages: number;
	text_size_px: number;
	turn: string;
	motion: string;
}

export function toPrefsPayload(settings: ReaderSettings): ReaderPrefsPayload {
	return {
		pace: settings.pace,
		pages: settings.pages,
		text_size_px: settings.textSize,
		turn: settings.turn,
		motion: settings.motion
	};
}

/** Read the server's record tolerantly, the same way storage is read. */
export function fromPrefsPayload(
	payload: Partial<ReaderPrefsPayload> | null,
	fallback: ReaderSettings
): ReaderSettings {
	if (!payload) return fallback;
	return coerce(
		{
			pace: payload.pace,
			pages: payload.pages,
			textSize: payload.text_size_px,
			turn: payload.turn,
			motion: payload.motion
		},
		fallback
	);
}

export function serializeSettings(settings: ReaderSettings): string {
	return JSON.stringify(settings);
}

/**
 * Read settings back, tolerantly. A field that is missing or not one of the
 * allowed values falls back on its own; a corrupt record throws nothing, because
 * a reader with broken storage must still get a paper.
 */
export function parseSettings(raw: string | null, fallback: ReaderSettings): ReaderSettings {
	if (!raw) return fallback;
	let parsed: unknown;
	try {
		parsed = JSON.parse(raw);
	} catch {
		return fallback;
	}
	if (typeof parsed !== 'object' || parsed === null) return fallback;
	return coerce(parsed as Record<string, unknown>, fallback);
}

/** Every field on its own: one bad value never discards the good ones. */
function coerce(record: Record<string, unknown>, fallback: ReaderSettings): ReaderSettings {
	const pace = record.pace === 'paper' || record.pace === 'magazine' ? record.pace : fallback.pace;
	const pages = record.pages === 1 || record.pages === 2 ? record.pages : fallback.pages;
	const turn = record.turn === 'none' || record.turn === 'slide' ? record.turn : fallback.turn;
	const motion = record.motion === 'auto' || record.motion === 'reduce' ? record.motion : fallback.motion;
	const size = record.textSize;
	const textSize =
		typeof size === 'number' && Number.isFinite(size) && size >= MIN_TEXT_SIZE && size <= MAX_TEXT_SIZE
			? onLadder(size)
			: fallback.textSize;
	return { pace, pages, textSize, turn, motion };
}

/** True when the live view is exactly the saved default, so saving is a no-op. */
export function isDefaultSettings(live: ReaderSettings, saved: ReaderSettings): boolean {
	return (
		live.pace === saved.pace &&
		live.pages === saved.pages &&
		live.textSize === saved.textSize &&
		live.turn === saved.turn &&
		live.motion === saved.motion
	);
}
