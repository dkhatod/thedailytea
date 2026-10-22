import { describe, expect, it } from 'vitest';
import {
	DEFAULT_TEXT_SIZE,
	MAX_TEXT_SIZE,
	MIN_TEXT_SIZE,
	STORAGE_KEY,
	TEXT_STEP,
	defaultSettings,
	isDefaultSettings,
	parseSettings,
	serializeSettings,
	stepTextSize,
	fromPrefsPayload,
	toPrefsPayload,
	VIEW_STORAGE_KEY,
	defaultView,
	modeOf,
	onZoomLadder,
	parseView,
	serializeView,
	settingsForMode
} from './settings';

describe('reader settings', () => {
	it('gives a wide screen two pages and a narrow one a single page', () => {
		expect(defaultSettings(1440).pages).toBe(2);
		expect(defaultSettings(899).pages).toBe(1);
		expect(defaultSettings(900).pages).toBe(2);
	});

	it('starts on paper pace, slide turn and system motion', () => {
		const settings = defaultSettings(1440);
		expect(settings.pace).toBe('paper');
		expect(settings.turn).toBe('slide');
		expect(settings.motion).toBe('auto');
		expect(settings.textSize).toBe(DEFAULT_TEXT_SIZE);
	});

	it('steps text size inside the readable range and stops at the ends', () => {
		expect(TEXT_STEP).toBe(1.5);
		expect(stepTextSize(DEFAULT_TEXT_SIZE, 1)).toBe(18.5);
		expect(stepTextSize(DEFAULT_TEXT_SIZE, -1)).toBe(15.5);
		expect(stepTextSize(MIN_TEXT_SIZE, -1)).toBe(MIN_TEXT_SIZE);
		expect(stepTextSize(MAX_TEXT_SIZE, 1)).toBe(MAX_TEXT_SIZE);
	});

	it('keeps every step on one ladder from the minimum', () => {
		let size = MIN_TEXT_SIZE;
		const ladder: number[] = [size];
		while (size < MAX_TEXT_SIZE) {
			size = stepTextSize(size, 1);
			ladder.push(size);
		}
		expect(ladder).toEqual([14, 15.5, 17, 18.5, 20, 21.5, 23, 24.5, 26]);
		expect(ladder).toContain(DEFAULT_TEXT_SIZE);
	});

	it('round-trips through storage', () => {
		const settings = { ...defaultSettings(1440), pace: 'magazine' as const, textSize: 20 };
		expect(parseSettings(serializeSettings(settings), defaultSettings(1440))).toEqual(settings);
	});

	it('snaps a stored size that is off the ladder back onto it', () => {
		const fallback = defaultSettings(1440);
		expect(parseSettings('{"textSize":20.5}', fallback).textSize).toBe(20);
	});

	it('falls back to the given defaults on junk rather than throwing', () => {
		const fallback = defaultSettings(1440);
		expect(parseSettings(null, fallback)).toEqual(fallback);
		expect(parseSettings('not json', fallback)).toEqual(fallback);
		expect(parseSettings('{"pages":3}', fallback).pages).toBe(fallback.pages);
		expect(parseSettings('{"pace":"column"}', fallback).pace).toBe(fallback.pace);
		expect(parseSettings('{"textSize":99}', fallback).textSize).toBe(fallback.textSize);
		expect(parseSettings('{"textSize":"big"}', fallback).textSize).toBe(fallback.textSize);
	});

	it('keeps the good fields when one field is bad', () => {
		const fallback = defaultSettings(1440);
		const parsed = parseSettings('{"pace":"magazine","pages":"two"}', fallback);
		expect(parsed.pace).toBe('magazine');
		expect(parsed.pages).toBe(fallback.pages);
	});

	it('knows when the live view is already the saved default', () => {
		const saved = defaultSettings(1440);
		expect(isDefaultSettings(saved, saved)).toBe(true);
		expect(isDefaultSettings({ ...saved, pages: 1 }, saved)).toBe(false);
		expect(isDefaultSettings({ ...saved, pace: 'magazine' }, saved)).toBe(false);
	});

	it('uses one storage key so an old lab cannot resurrect its own', () => {
		expect(STORAGE_KEY).toBe('tdt-reader-settings-v1');
	});
});

describe('the record the API stores', () => {
	it('maps the reader settings to the API shape', () => {
		const settings = { ...defaultSettings(1440), pace: 'magazine' as const, textSize: 20 };
		expect(toPrefsPayload(settings)).toEqual({
			pace: 'magazine',
			pages: 2,
			text_size_px: 20,
			turn: 'slide',
			motion: 'auto'
		});
	});

	it('reads the API shape back into settings', () => {
		const fallback = defaultSettings(1440);
		const restored = fromPrefsPayload(
			{ pace: 'magazine', pages: 1, text_size_px: 20, turn: 'none', motion: 'reduce' },
			fallback
		);
		expect(restored).toEqual({
			pace: 'magazine',
			pages: 1,
			textSize: 20,
			turn: 'none',
			motion: 'reduce'
		});
	});

	it('round-trips through the API shape', () => {
		const settings = { ...defaultSettings(1440), pages: 1 as const, textSize: 15.5 };
		expect(fromPrefsPayload(toPrefsPayload(settings), defaultSettings(1440))).toEqual(settings);
	});

	it('falls back on a missing record rather than refusing to draw a paper', () => {
		const fallback = defaultSettings(1440);
		expect(fromPrefsPayload(null, fallback)).toEqual(fallback);
	});

	it('keeps the good fields when the server sends a bad one', () => {
		const fallback = defaultSettings(1440);
		const restored = fromPrefsPayload(
			{ pace: 'magazine', pages: 9, text_size_px: 200 },
			fallback
		);
		expect(restored.pace).toBe('magazine');
		expect(restored.pages).toBe(fallback.pages);
		expect(restored.textSize).toBe(fallback.textSize);
	});
});

describe('the three presentations', () => {
	it('reads a mode from the stored record', () => {
		expect(modeOf({ ...defaultSettings(1440), pages: 1 })).toBe('single');
		expect(modeOf({ ...defaultSettings(1440), pace: 'magazine', pages: 2 })).toBe('magazine');
		expect(modeOf({ ...defaultSettings(1440), pace: 'paper', pages: 2 })).toBe('newspaper');
	});

	it('maps a mode back to a record that round-trips', () => {
		const start = defaultSettings(1440);
		for (const mode of ['newspaper', 'magazine', 'single'] as const) {
			expect(modeOf(settingsForMode(start, mode))).toBe(mode);
		}
	});

	it('keeps the reader’s text size and motion when the mode changes', () => {
		const start = { ...defaultSettings(1440), textSize: 20, motion: 'reduce' as const };
		const next = settingsForMode(start, 'single');
		expect(next.textSize).toBe(20);
		expect(next.motion).toBe('reduce');
		expect(next.pages).toBe(1);
	});
});

describe('browser-local reading appearance', () => {
	it('starts warm and quiet', () => {
		expect(defaultView()).toEqual({
			paper: 'newsprint',
			articleTheme: 'light',
			articleFont: 'serif',
			defaultZoom: 1
		});
	});

	it('round-trips through storage', () => {
		const view = {
			paper: 'bright' as const,
			articleTheme: 'night' as const,
			articleFont: 'sans' as const,
			defaultZoom: 1.5
		};
		expect(parseView(serializeView(view))).toEqual(view);
	});

	it('snaps a stored zoom to the quarter-step ladder', () => {
		expect(onZoomLadder(1.31)).toBe(1.25);
		expect(onZoomLadder(1.4)).toBe(1.5);
		expect(onZoomLadder(0.5)).toBe(1);
		expect(onZoomLadder(9)).toBe(2);
	});

	it('falls back one bad field at a time', () => {
		const parsed = parseView('{"paper":"bright","articleTheme":"violet","defaultZoom":9}');
		expect(parsed.paper).toBe('bright');
		expect(parsed.articleTheme).toBe('light');
		expect(parsed.defaultZoom).toBe(1);
		expect(parseView('not json').paper).toBe('newsprint');
	});

	it('uses a view key separate from the server record', () => {
		expect(VIEW_STORAGE_KEY).toBe('tdt-reader-view-v1');
	});
});
