/** The Memory row's delayed Forget, through the only browser boundary (ADR-0126). */
import { json } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../../lib/server/api';
import type { RequestHandler } from './$types';

export const DELETE: RequestHandler = async (event) => {
	const result = await apiFetch(event, `/v1/profiles/${encodeURIComponent(event.params.slug)}/memory`, {
		method: 'DELETE'
	});
	if (!result.ok) {
		return json({ message: messageFor(result.code) }, {
			status: result.status >= 500 ? 502 : result.status,
			headers: { 'cache-control': 'private, no-store' }
		});
	}
	return json({ ok: true }, { headers: { 'cache-control': 'private, no-store' } });
};
