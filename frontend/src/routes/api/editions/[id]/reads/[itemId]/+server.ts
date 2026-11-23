/**
 * Undo one recorded open (ADR-0096 §4: "Forget what I opened").
 *
 * The API's `DELETE /v1/editions/{id}/reads/{item_id}` exists; this is its door, on the same
 * rules as the `POST` beside it: the session decides whose rows, and another reader's edition is
 * a 404 from the API rather than a 403 invented here.
 */
import { contentProxy } from '#lib/server/contentProxy.js';
import type { RequestHandler } from './$types';

export const DELETE: RequestHandler = (event) =>
	contentProxy(
		event,
		`/v1/editions/${encodeURIComponent(event.params.id)}/reads/${encodeURIComponent(event.params.itemId)}`,
		{ method: 'DELETE' }
	);
