import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import {
	loadLocalSettings,
	loadLocalView,
	persistView,
	readPosition,
	saveLocalSettings,
	savePosition
} from './persistence';
import { defaultSettings, defaultView, STORAGE_KEY, VIEW_STORAGE_KEY, type ReaderSettings } from './settings';

function memoryStorage(): Storage {
	const map = new Map<string, string>();
	return {
		getItem: (key: string) => map.get(key) ?? null,
		setItem: (key: string, value: string) => void map.set(key, value),
		removeItem: (key: string) => void map.delete(key),
		clear: () => map.clear(),
		key: (index: number) => [...map.keys()][index] ?? null,
		get length() {
			return map.size;
		}
	} as Storage;
}

beforeEach(() => {
	vi.stubGlobal('localStorage', memoryStorage());
});

afterEach(() => {
	vi.unstubAllGlobals();
});

describe('positions', () => {
	it('round-trips the page the reader stopped on', () => {
		savePosition('Morning|2026-10-20', 4);
		expect(readPosition('Morning|2026-10-20', 8)).toBe(4);
	});

	it('keeps one position per edition', () => {
		savePosition('Morning|2026-10-20', 4);
		savePosition('Evening|2026-10-20', 2);
		expect(readPosition('Morning|2026-10-20', 8)).toBe(4);
		expect(readPosition('Evening|2026-10-20', 6)).toBe(2);
	});

	it('answers null for a stored page past the end of the edition', () => {
		savePosition('Morning|2026-10-20', 9);
		expect(readPosition('Morning|2026-10-20', 8)).toBeNull();
	});

	it('answers null when the stored entry is corrupt', () => {
		globalThis.localStorage.setItem('tdt-reader-pos-v1', '{not json');
		expect(readPosition('Morning|2026-10-20', 8)).toBeNull();
	});

	it('answers null for an edition that was never read', () => {
		expect(readPosition('Morning|2026-10-19', 8)).toBeNull();
	});
});

describe('settings and view', () => {
	it('round-trips the device settings', () => {
		const settings: ReaderSettings = { ...defaultSettings(1024), pages: 1, turn: 'slide' };
		saveLocalSettings(settings);
		expect(loadLocalSettings(defaultSettings(1024))).toEqual(settings);
	});

	it('falls back when the stored settings are corrupt', () => {
		globalThis.localStorage.setItem(STORAGE_KEY, '{not json');
		expect(loadLocalSettings(defaultSettings(1024))).toEqual(defaultSettings(1024));
	});

	it('round-trips the device view', () => {
		const view = { ...defaultView(), defaultZoom: 1.25 };
		persistView(view);
		expect(loadLocalView(defaultView())).toEqual(view);
	});

	it('snaps a stored zoom to the quarter-step ladder', () => {
		persistView({ ...defaultView(), defaultZoom: 1.2 });
		expect(loadLocalView(defaultView()).defaultZoom).toBe(1.25);
	});

	it('falls back when the stored view is corrupt', () => {
		globalThis.localStorage.setItem(VIEW_STORAGE_KEY, '{not json');
		expect(loadLocalView(defaultView())).toEqual(defaultView());
	});

	it('keeps working when storage refuses', () => {
		vi.stubGlobal('localStorage', undefined);
		expect(() => savePosition('Morning|2026-10-20', 1)).not.toThrow();
		expect(readPosition('Morning|2026-10-20', 8)).toBeNull();
	});
});
