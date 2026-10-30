/**
 * Hover-intent prefetch cache for source settings reads.
 *
 * The card opens on pointerdown and a mouse hover starts the BFF read a
 * moment earlier, so a click after hover finds a warm entry and opens
 * without waiting. Pure fetch bookkeeping: no DOM, no SvelteKit — the
 * caller decides when to prefetch (hover dwell) and owns the URL.
 */
import type { SourceSettings } from './schemaForm';

/** How long a prefetched read stays openable. Settings change rarely; a
 * stale entry self-corrects because a save invalidates its source. */
const TTL_MS = 60_000;

interface Entry {
	settings: SourceSettings;
	at: number;
}

/** A settings read: the caller supplies the fetch so this module stays DOM-free. */
export type Fetcher = (signal: AbortSignal) => Promise<Response>;

export type PrefetchResult =
	| { kind: 'ok'; settings: SourceSettings }
	| { kind: 'failed' }
	| { kind: 'aborted' };

const cache = new Map<string, Entry>();

interface InFlight {
	controller: AbortController;
	promise: Promise<PrefetchResult>;
}

const inflight = new Map<string, InFlight>();

/** A warm, unexpired entry for `id`, or null. */
export function cachedSettings(id: string, now = Date.now()): SourceSettings | null {
	const entry = cache.get(id);
	if (!entry) return null;
	if (now - entry.at > TTL_MS) {
		cache.delete(id);
		return null;
	}
	return entry.settings;
}

/** Drop one source's entry (a save superseded it). */
export function invalidateSettings(id: string): void {
	cache.delete(id);
	inflight.get(id)?.controller.abort();
	inflight.delete(id);
}

/**
 * Read and cache one source's settings, deduping concurrent reads.
 * Resolves `failed` when the read errors and `aborted` when
 * `abortPrefetches()` lands on it — the caller treats those differently:
 * `failed` falls back to a server-rendered open, `aborted` does nothing.
 */
export function prefetchSettings(id: string, fetcher: Fetcher): Promise<PrefetchResult> {
	const hit = cachedSettings(id);
	if (hit) return Promise.resolve({ kind: 'ok', settings: hit });
	const existing = inflight.get(id);
	if (existing) return existing.promise;

	const controller = new AbortController();
	const promise: Promise<PrefetchResult> = Promise.resolve()
		.then(async (): Promise<PrefetchResult> => {
			if (controller.signal.aborted) return { kind: 'aborted' };
			const response = await fetcher(controller.signal);
			if (controller.signal.aborted) return { kind: 'aborted' };
			if (!response.ok) return { kind: 'failed' };
			const settings = (await response.json()) as SourceSettings;
			// Cancellation can arrive while the body is being decoded.
			if (controller.signal.aborted) return { kind: 'aborted' };
			cache.set(id, { settings, at: Date.now() });
			return { kind: 'ok', settings };
		})
		.catch((): PrefetchResult => ({ kind: controller.signal.aborted ? 'aborted' : 'failed' }))
		.finally(() => {
			// An older, aborted read must not remove its replacement.
			if (inflight.get(id) === entry) inflight.delete(id);
		});
	const entry: InFlight = { controller, promise };
	inflight.set(id, entry);
	return promise;
}

/** Navigation/unmount ends the cache lifetime, including across login changes. */
export function abortPrefetches(): void {
	for (const entry of inflight.values()) entry.controller.abort();
	inflight.clear();
	cache.clear();
}
