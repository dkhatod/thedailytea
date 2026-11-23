/**
 * Every other act the reader did with one printed piece (ADR-0096 amendment 1 §4.2).
 *
 * `POST` beside this file records the open; this records what the reader did around it — a page
 * seen unopened, a quick leave, the deepest point reached, a dismissal. One `PUT` carries them all
 * because every act is one monotonic merge into one row; four routes would be four proxies for one
 * statement.
 *
 * The body's shape is checked here, where the browser's words are: a boolean act is a boolean and
 * `depth_bp` is a share of the piece in basis points (0…10000), so a malformed call is a 400
 * rather than a 422 from a route that should have caught it. What an id names, and whose edition
 * it is, stay the API's answers: another reader's edition is its 404, never a 403 invented here.
 */
import { error } from '@sveltejs/kit';
import { contentProxy } from '#lib/server/contentProxy.js';
import type { ReadAct } from '#lib/api/reads.js';
import type { RequestHandler } from './$types';

/** The acts a body may state, in the one shape the API accepts. */
const ACTS = ['opened', 'seen', 'passed', 'dismissed'] as const;

/**
 * The act a body states, or a 400. Only stated fields are forwarded, so the body the API sees is
 * exactly what the reader did; a body that states no act is refused here rather than sent as a
 * request the record could not answer.
 */
function readAct(body: unknown): ReadAct {
	if (typeof body !== 'object' || body === null || Array.isArray(body)) error(400, 'invalid act');
	const stated = body as Record<string, unknown>;
	const act: ReadAct = {};
	for (const name of ACTS) {
		const value = stated[name];
		if (value === undefined) continue;
		if (typeof value !== 'boolean') error(400, `${name} must be boolean`);
		act[name] = value;
	}
	if (stated.depth_bp !== undefined) {
		const depth = stated.depth_bp;
		if (typeof depth !== 'number' || !Number.isInteger(depth) || depth < 0 || depth > 10000) {
			error(400, 'depth_bp must be an integer 0…10000');
		}
		act.depth_bp = depth;
	}
	if (Object.keys(act).length === 0) error(400, 'state at least one act');
	return act;
}

/**
 * Undo one recorded row (ADR-0096 §4). The `POST` above records an open and this removes the row
 * the act route wrote; the API's `DELETE /v1/editions/{id}/reads/{item_id}` owns the answer, and
 * another reader's edition is its 404 rather than a 403 invented here.
 */
export const DELETE: RequestHandler = (event) =>
	contentProxy(
		event,
		`/v1/editions/${encodeURIComponent(event.params.id)}/reads/${encodeURIComponent(event.params.itemId)}`,
		{ method: 'DELETE' }
	);

export const PUT: RequestHandler = async (event) => {
	let body: unknown;
	try {
		body = await event.request.json();
	} catch {
		error(400, 'invalid JSON');
	}
	return contentProxy(
		event,
		`/v1/editions/${encodeURIComponent(event.params.id)}/reads/${encodeURIComponent(event.params.itemId)}`,
		{ method: 'PUT', body: readAct(body) }
	);
};

