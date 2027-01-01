export interface ReadingPassage {
	blockIndex: number;
	startOffset: number;
	endOffset: number;
}

export interface ReadingContext {
	path: string;
	itemId: string;
	versionId: string;
	passage?: ReadingPassage;
}

const key = 'tdt-reading-context';

function passageOf(value: unknown): ReadingPassage | undefined {
	if (!value || typeof value !== 'object') return undefined;
	const { blockIndex, startOffset, endOffset } = value as Record<string, unknown>;
	if (!Number.isInteger(blockIndex) || !Number.isInteger(startOffset) || !Number.isInteger(endOffset)) return undefined;
	if ((blockIndex as number) < 0 || (startOffset as number) < 0 || (endOffset as number) <= (startOffset as number)) return undefined;
	return { blockIndex: blockIndex as number, startOffset: startOffset as number, endOffset: endOffset as number };
}

export function readReadingContext(storage: Storage): ReadingContext | null {
	try {
		const value: unknown = JSON.parse(storage.getItem(key) ?? 'null');
		if (!value || typeof value !== 'object') return null;
		const { path, itemId, versionId, passage } = value as Record<string, unknown>;
		if (typeof path !== 'string' || !/^\/papers\/[^/]+\/editions\/\d+\/?$/.test(path) || typeof itemId !== 'string' || typeof versionId !== 'string' || Boolean(itemId) !== Boolean(versionId)) return null;
		const context: ReadingContext = { path, itemId, versionId };
		const found = versionId ? passageOf(passage) : undefined;
		if (found) context.passage = found;
		return context;
	} catch { return null; }
}

export function writeReadingContext(storage: Storage, context: ReadingContext): void {
	try {
		const payload: ReadingContext = { path: context.path, itemId: context.itemId, versionId: context.versionId };
		if (context.passage && context.versionId) payload.passage = passageOf(context.passage);
		storage.setItem(key, JSON.stringify(payload));
	} catch {}
}
