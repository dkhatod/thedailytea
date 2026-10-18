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
	toPrefsPayload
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
