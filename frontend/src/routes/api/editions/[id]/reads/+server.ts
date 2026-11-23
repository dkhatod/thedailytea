/**
 * What the reader opened of one edition (ADR-0096 §3c; docs/auth-and-api.md §5).
 *
 * An outcome is opening the full article in the reader *from the paper*, so the writer is one
 * call per open. The API's own `POST /v1/editions/{id}/reads` is already idempotent, and its
 * insert selects from `edition_items`, so an item that is not on the edition is a 404 by the
 * statement itself. Both ids are passed through untouched: the API owns what a valid id is, and
 * another reader's edition is a 404 from there, never a 403 invented here. The session decides
 * whose rows.
 */
import { error } from '@sveltejs/kit';
import { contentProxy } from '#lib/server/contentProxy.js';
import type { RequestHandler } from './$types';

export const POST: RequestHandler = async (event) => {
	let body: unknown;
	try {
		body = await event.request.json();
	} catch {
		error(400, 'invalid JSON');
	}
	const itemId = (body as { item_id?: unknown } | null)?.item_id;
	// The one field the API needs. Whether it names an item of this edition is the API's answer,
	// and it answers it with one statement rather than a check beside a write.
	if (typeof itemId !== 'string' || !itemId) error(400, 'item_id required');
	return contentProxy(event, `/v1/editions/${encodeURIComponent(event.params.id)}/reads`, {
		method: 'POST',
		body: { item_id: itemId }
	});
};
