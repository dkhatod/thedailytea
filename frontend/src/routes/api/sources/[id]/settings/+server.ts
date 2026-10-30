/** Fresh, authenticated BFF read for source popups; never expose the internal API. */
import { json } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../../../../lib/server/api';
import type { SourceSettings } from '../../../../../lib/settings/schemaForm';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async (event) => {
	const result = await apiFetch<SourceSettings>(event, `/v1/sources/${encodeURIComponent(event.params.id)}/settings`);
	const headers = { 'cache-control': 'private, no-store' };
	if (!result.ok) {
		return json({ message: messageFor(result.code) }, { status: result.status >= 500 ? 502 : result.status, headers });
	}
	return json(result.data, { headers });
};
