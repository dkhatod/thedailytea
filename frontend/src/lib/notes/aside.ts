// Set aside is a per-note, per-device presentation judgment about a shared
// comment: sink it out of this note's list, bring it back when asked. It is
// stored on this device, keyed by account and note, and never crosses the API:
// the comment itself and any pin for it are the account's, the sink is ours.
//
// One storage key per account holds a table of note key → mark ids, mirroring
// how device geometry is persisted. Reads and writes tolerate blocked and
// corrupt storage: the in-memory state always wins and the UI keeps working.

const PREFIX = 'tdt-notebook-aside:';

export function asideStorageKey(userId: string): string {
	return `${PREFIX}${encodeURIComponent(userId)}`;
}

type Table = Record<string, string[]>;

function readTable(raw: string | null): Table {
	if (!raw) return {};
	try {
		const value: unknown = JSON.parse(raw);
		if (typeof value !== 'object' || value === null || Array.isArray(value)) return {};
		const table: Table = {};
		for (const [key, ids] of Object.entries(value)) {
			if (Array.isArray(ids) && ids.every((id) => typeof id === 'string')) table[key] = ids;
		}
		return table;
	} catch {
		return {};
	}
}

export function readAsideIds(userId: string, noteKey: string, store: Storage): string[] {
	if (!noteKey) return [];
	try {
		return readTable(store.getItem(asideStorageKey(userId)))[noteKey] ?? [];
	} catch {
		return [];
	}
}

/** Returns false when the store was blocked; the caller keeps its state. */
export function writeAsideIds(userId: string, noteKey: string, ids: string[], store: Storage): boolean {
	if (!noteKey) return false;
	try {
		const table = readTable(store.getItem(asideStorageKey(userId)));
		if (ids.length) table[noteKey] = ids;
		else delete table[noteKey];
		store.setItem(asideStorageKey(userId), JSON.stringify(table));
		return true;
	} catch {
		return false;
	}
}
