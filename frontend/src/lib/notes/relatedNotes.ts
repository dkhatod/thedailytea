/** Read-only relationships use each note's own saved item identity, never titles. */
import { loadKept, type KeptMaterial } from '../api/notes';
import { loadSource } from '../api/itemVersions';

export interface ReadingCandidate { key: string; id: string }

const readers = {
	kept: loadKept,
	item: async (id: string) => (await loadSource({ kind: 'version', id, title: 'Saved source' }))?.itemId ?? null
};

export async function relatedNotes(
	current: KeptMaterial,
	candidates: ReadingCandidate[],
	signal?: AbortSignal,
	read = readers
): Promise<{ keys: string[]; incomplete: boolean } | null> {
	const versions = new Map<string, Promise<string | null>>();
	let incomplete = false;
	async function items(material: KeptMaterial): Promise<Set<string>> {
		const ids = new Set(material.sources.map(source => source.itemId));
		for (const version of new Set(material.marks.map(mark => mark.itemVersionId))) {
			if (signal?.aborted) break;
			let pending = versions.get(version);
			if (!pending) {
				pending = Promise.resolve().then(() => read.item(version)).catch(() => null);
				versions.set(version, pending);
			}
			const id = await pending;
			if (id) ids.add(id);
			else incomplete = true;
		}
		return ids;
	}

	if (signal?.aborted) return null;
	const own = await items(current);
	if (signal?.aborted) return null;
	if (!own.size) return { keys: [], incomplete };
	const matched = new Set<string>();
	let cursor = 0;
	// Four workers bound in-flight lookups; cancellation stops scheduling new work.
	await Promise.all(Array.from({ length: Math.min(4, candidates.length) }, async () => {
		while (!signal?.aborted) {
			const note = candidates[cursor++];
			if (!note) break;
			try {
				const material = await read.kept(note.id);
				if (signal?.aborted) break;
				if (!material) { incomplete = true; continue; }
				const sources = await items(material);
				if ([...sources].some(id => own.has(id))) matched.add(note.key);
			} catch { incomplete = true; }
		}
		return undefined;
	}));
	return signal?.aborted ? null : { keys: candidates.filter(note => matched.has(note.key)).map(note => note.key), incomplete };
}
