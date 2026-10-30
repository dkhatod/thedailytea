/**
 * Which notes pin a given mark (highlight)?
 *
 * The magnifier on a comment asks this: "where else did I keep this passage?" The
 * answer is a property of `note_marks` (one narrow link row per pin), but the
 * notebook already holds every note and a warm `keptByNote` cache, so we answer it
 * locally by reading each note's kept material — the same bounded fan-out
 * `relatedNotes.ts` uses for its item relationships. No extra endpoint, and the
 * cache makes repeat searches cheap.
 *
 * Reads are injected, so the fan-out is testable without the network.
 */
import { loadKept, type KeptMaterial } from '../api/notes';

export interface KeptSearchResult {
	/** Local note keys that pin the mark. */
	keys: string[];
	/** True when some note's kept material could not be read, so the answer is partial. */
	incomplete: boolean;
}

export interface KeptCandidate {
	/** Local note key (stable across the note's life). */
	key: string;
	/** Server id, or null while the note exists only on this device. */
	id: string | null;
}

/**
 * Bounded fan-out: at most `workers` reads in flight. Swallows a failed read into
 * `incomplete` rather than rejecting, because a partial answer is still useful and
 * the caller must not lose the notes it did read.
 */
export async function notesKeepingMark(
	highlightId: string,
	candidates: KeptCandidate[],
	read: (noteId: string) => Promise<KeptMaterial | null> = loadKept,
	workers = 4
): Promise<KeptSearchResult> {
	const keys: string[] = [];
	let incomplete = false;
	let cursor = 0;
	await Promise.all(
		Array.from({ length: Math.min(workers, Math.max(candidates.length, 1)) }, async () => {
			while (cursor < candidates.length) {
				const note = candidates[cursor++];
				if (!note?.id) continue;
				try {
					const material = await read(note.id);
					if (material === null) {
						incomplete = true;
						continue;
					}
					if (material.marks.some((mark) => mark.highlightId === highlightId)) keys.push(note.key);
				} catch {
					incomplete = true;
				}
			}
			return undefined;
		})
	);
	// Keep the caller's note order, so the library lists them as it already does.
	const matched = new Set(keys);
	return { keys: candidates.filter((note) => matched.has(note.key)).map((note) => note.key), incomplete };
}
