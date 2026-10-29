import type { components } from './generated/client';

export type ItemSearchRequest = components['schemas']['ItemSearchRequest'];
export type ItemSearchResponse = components['schemas']['ItemSearchResponse'];
export type ItemSearchResult = components['schemas']['ItemSearchResult'];
export type SearchOutcome = { ok: true; page: ItemSearchResponse } | { ok: false; kind: 'invalid' | 'unavailable' };

function validResult(value: unknown): value is ItemSearchResult {
	if (!value || typeof value !== 'object') return false;
	const row = value as Record<string, unknown>;
	return ['item_id', 'item_version_id', 'source_id', 'source_name', 'type', 'fetched_at'].every(key => typeof row[key] === 'string') && ['title', 'url', 'published_at'].every(key => row[key] === null || typeof row[key] === 'string');
}

/** Search terms stay in the request body, never a URL or device preference. */
export async function searchItems(input: ItemSearchRequest): Promise<SearchOutcome> {
	try {
		const response = await fetch('/api/items/search', {
			method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(input)
		});
		if (!response.ok) return { ok: false, kind: response.status === 400 || response.status === 422 ? 'invalid' : 'unavailable' };
		const page: unknown = await response.json();
		if (!page || typeof page !== 'object' || !Array.isArray((page as ItemSearchResponse).items) || !('next_cursor' in page) || !((page as ItemSearchResponse).next_cursor === null || typeof (page as ItemSearchResponse).next_cursor === 'string') || !(page as ItemSearchResponse).items.every(validResult)) return { ok: false, kind: 'unavailable' };
		return { ok: true, page: page as ItemSearchResponse };
	} catch {
		return { ok: false, kind: 'unavailable' };
	}
}
