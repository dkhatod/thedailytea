/**
 * Session-scoped read cache for the notebook's reading data (kept material, source
 * content, and the marks under each source/version).
 *
 * Why it exists: the notebook points at a cloud database (Supabase, ~100–250 ms per
 * round trip), and it reads the same data over and over — on every note switch, every
 * re-open of a source, every pin. Reading it live each time is what makes the margin
 * feel like it "loads". This serves the last-known value instantly (stale) and
 * revalidates in the background (fresh), so revisits feel local.
 *
 * It is a module, not a component, so the cache survives the notebook's view switches
 * within a session and resets on the next page load (a fresh session re-reads once,
 * which the server load already covers for the first note). Components own their
 * reactive state: they read a cache map for the instant value and pass a commit that
 * guards their own selection, so a superseded read never clobbers a newer one.
 */
import type { KeptMaterial } from '../api/notes';
import type { NotebookSource } from '../api/itemVersions';
import type { Mark } from '../reader/marks';

/** A note's kept material, by its server id. */
export const keptByNote = new Map<string, KeptMaterial>();
/** A source's content, by `item:<id>` / `version:<id>`. */
export const sourceByIdentity = new Map<string, NotebookSource>();
/** The marks under a version, by version id. */
export const marksByVersion = new Map<string, Mark[]>();

/** One in-flight read per key: concurrent callers share a single cloud round trip. */
const inflight = new Map<string, Promise<unknown>>();

/**
 * A deduplicated read. The first caller fires the fetch; callers for the same key
 * that arrive before it settles join the same promise instead of firing another
 * round trip. A non-`null` result is stored; `null` (the server did not answer) is
 * not cached, so the previous value stays authoritative.
 */
export function once<T>(
	key: string,
	cache: Map<string, T>,
	fetcher: () => Promise<T | null>
): Promise<T | null> {
	const existing = inflight.get(key);
	if (existing) return existing as Promise<T | null>;
	const job = (async () => {
		try {
			const fresh = await fetcher();
			if (fresh !== null) cache.set(key, fresh);
			return fresh;
		} finally {
			inflight.delete(key);
		}
	})();
	inflight.set(key, job);
	return job;
}

/**
 * Stale-while-revalidate: serve the cache instantly (an already-resolved promise) and
 * warm it in the background, so the caller renders the last-known value now and the
 * next visit finds it fresh. A miss fetches as usual and fills the cache.
 */
export function swr<T>(
	key: string,
	cache: Map<string, T>,
	fetcher: () => Promise<T | null>
): Promise<T | null> {
	const hit = cache.get(key);
	if (hit !== undefined) {
		void once(key, cache, fetcher);
		return Promise.resolve(hit);
	}
	return once(key, cache, fetcher);
}

/** A mutation (pin, keep, release, attach) changes what it touches; drop it so the
 *  next read is fresh instead of serving the pre-mutation value. */
export function invalidate(noteId?: string, sourceKeys: string[] = [], versionIds: string[] = []): void {
	if (noteId) keptByNote.delete(noteId);
	for (const key of sourceKeys) sourceByIdentity.delete(key);
	for (const versionId of versionIds) marksByVersion.delete(versionId);
}
