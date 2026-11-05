/** Saved source identity is not a title or a publisher URL (ADR-0027). */
import type { components } from './generated/client';
import type { BodyBlock, EditionItem } from '../layout/types';

export interface SourceIdentity { kind: 'version' | 'item'; id: string; title: string; blockIndex?: number; provenance?: 'preview'; sourceName?: string }
export interface NotebookSource { id: string; itemId: string; item: EditionItem }
type Version = components['schemas']['ItemVersionOut'];

function isBlock(value: unknown): value is BodyBlock {
	if (!value || typeof value !== 'object') return false;
	const block = value as Record<string, unknown>;
	switch (block.kind) {
		case 'paragraph': case 'quote': case 'code': return typeof block.text === 'string';
		case 'heading': return typeof block.text === 'string' && Number.isInteger(block.level);
		case 'image': return typeof block.url === 'string';
		case 'list': return typeof block.ordered === 'boolean' && Array.isArray(block.items) && block.items.every((item) => typeof item === 'string');
		default: return false;
	}
}

export async function loadSource(identity: SourceIdentity): Promise<NotebookSource | null> {
	try {
		const path = identity.kind === 'version' ? `/api/item-versions/${encodeURIComponent(identity.id)}` : `/api/items/${encodeURIComponent(identity.id)}/latest-version`;
		const response = await fetch(path);
		if (!response.ok) return null;
		const row = await response.json() as Version;
		if (!row.item_version_id || !row.item_id || !row.payload || typeof row.payload !== 'object' || Array.isArray(row.payload)) return null;
		if ((identity.kind === 'version' ? row.item_version_id : row.item_id) !== identity.id) return null;
		const body = row.payload.body ?? [];
		// Never filter or reorder blocks: that would shift the annotation anchors.
		if (!Array.isArray(body) || !body.every(isBlock)) return null;
		let publication = identity.sourceName || 'Saved source';
		try { if (row.url && !identity.sourceName) publication = new URL(row.url).hostname; } catch { /* No URL lookup or fallback fetch. */ }
		return { id: row.item_version_id, itemId: row.item_id, item: {
			sectionKey: identity.provenance === 'preview' ? 'Saved version' : identity.kind === 'version' ? 'Marked version' : 'Latest saved version',
			position: 0, type: row.type, title: row.title ?? 'Untitled article', source: publication,
			url: row.url, publishedAt: row.published_at, itemVersionId: row.item_version_id,
			body, summary: typeof row.payload.summary === 'string' ? row.payload.summary : undefined,
			byline: typeof row.payload.author === 'string' ? row.payload.author : undefined, reasons: []
		} };
	} catch { return null; }
}
