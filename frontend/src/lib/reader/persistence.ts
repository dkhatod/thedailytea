/**
 * The reader's device memory (docs/reader-rebuild-design.md).
 *
 * The database keeps the reader's saved settings; the device keeps everything
 * else: the reading view, and where the reader stopped in each edition.
 * Storage may refuse (a private window), so every call fails closed: the
 * reader keeps working for this visit. The keys and shapes live here, so no
 * other file re-invents them.
 */
import {
	STORAGE_KEY,
	VIEW_STORAGE_KEY,
	parseSettings,
	parseView,
	serializeSettings,
	serializeView,
	type ReaderSettings,
	type ReaderView
} from './settings';

/** The one localStorage entry that remembers, per edition, where the reader stopped. */
const POSITION_KEY = 'tdt-reader-pos-v1';

/** Storage, or nothing when a private window refuses. */
function store(): Storage | null {
	try {
		return globalThis.localStorage ?? null;
	} catch {
		return null;
	}
}

export function loadLocalSettings(fallback: ReaderSettings): ReaderSettings {
	return parseSettings(store()?.getItem(STORAGE_KEY) ?? null, fallback);
}

export function saveLocalSettings(settings: ReaderSettings): void {
	try {
		store()?.setItem(STORAGE_KEY, serializeSettings(settings));
	} catch {
		// The database copy is still worth trying.
	}
}

export function loadLocalView(fallback: ReaderView): ReaderView {
	return parseView(store()?.getItem(VIEW_STORAGE_KEY) ?? null, fallback);
}

export function persistView(view: ReaderView): void {
	try {
		store()?.setItem(VIEW_STORAGE_KEY, serializeView(view));
	} catch {
		// The reader keeps the choice in memory for this visit.
	}
}

type StoredPosition = number | { index: number; frame: string } | { frames: Record<string, number> };

/**
 * Paper is a habit: reopening the same edition should put the reader back on
 * the page they were reading, not on the cover.
 */
export function readPosition(editionKey: string, pageCount: number, frame: string | null = null): number | null {
	try {
		const raw = store()?.getItem(POSITION_KEY);
		if (!raw) return null;
		const all = JSON.parse(raw) as Record<string, StoredPosition>;
		const value = all[editionKey];
		const found = typeof value === 'number' ? (frame === null ? value : null)
			: value && 'frames' in value ? (frame === null ? null : value.frames[frame])
			: value && value.frame === frame ? value.index : null;
		return typeof found === 'number' && found >= 0 && found < pageCount ? found : null;
	} catch {
		return null;
	}
}

export function savePosition(editionKey: string, pageIndex: number, frame: string | null = null): void {
	try {
		const storage = store();
		if (!storage) return;
		const raw = storage.getItem(POSITION_KEY);
		const all = raw ? (JSON.parse(raw) as Record<string, StoredPosition>) : {};
		if (frame === null) {
			all[editionKey] = pageIndex;
		} else {
			const previous = all[editionKey];
			const frames = previous && typeof previous !== 'number'
				? ('frames' in previous ? previous.frames : { [previous.frame]: previous.index }) : {};
			all[editionKey] = { frames: { ...frames, [frame]: pageIndex } };
		}
		storage.setItem(POSITION_KEY, JSON.stringify(all));
	} catch {
		// Storage refused; the reader still works for this visit.
	}
}
