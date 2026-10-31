/** Per-tab navigation context only; never contains article text or credentials. */
export interface ReadingContext { path: string; itemId: string; versionId: string }
const key = 'tdt-reading-context';

export function readReadingContext(storage: Storage): ReadingContext | null {
	try {
		const value: unknown = JSON.parse(storage.getItem(key) ?? 'null');
		if (!value || typeof value !== 'object') return null;
		const { path, itemId, versionId } = value as Record<string, unknown>;
		if (typeof path !== 'string' || !/^\/papers\/[^/]+\/editions\/\d+\/?$/.test(path) || typeof itemId !== 'string' || typeof versionId !== 'string' || Boolean(itemId) !== Boolean(versionId)) return null;
		return { path, itemId, versionId };
	} catch { return null; }
}

export function writeReadingContext(storage: Storage, context: ReadingContext): void {
	try { storage.setItem(key, JSON.stringify(context)); } catch { /* navigation remains usable */ }
}
