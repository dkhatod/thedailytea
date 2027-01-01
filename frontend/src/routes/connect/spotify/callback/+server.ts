/**
 * Where Spotify sends the browser back after sign-in (docs/plugins.md).
 *
 * This is a plain GET: the address is `<PUBLIC_BASE_URL>/connect/spotify/callback`,
 * and it must match a Redirect URI registered on the Spotify app. It does no
 * thinking of its own. It hands `state` and `code` (or `error`) to the API,
 * which checks the one-time state belongs to this signed-in user, swaps the code
 * for tokens and stores them. Then it sends the browser on with a plain notice.
 *
 * Nothing secret is in the URL it redirects to: not the code, not a token.
 */
import { redirect, type RequestHandler } from '@sveltejs/kit';
import { landingPath } from '../../../../lib/paper/connections';
import { apiFetch } from '../../../../lib/server/api';

const PROVIDER = 'spotify';

export const GET: RequestHandler = async (event) => {
	const params = event.url.searchParams;
	const state = params.get('state');
	const code = params.get('code');
	const error = params.get('error');
	// No state: this was not a return from a sign-in we started.
	if (!state) redirect(303, landingPath(null, { error: 'invalid_state', provider: PROVIDER }));

	const body: Record<string, unknown> = { state };
	if (code) body.code = code;
	if (error) body.error = error;
	const result = await apiFetch<{ return_to: string }>(
		event,
		`/v1/connections/${PROVIDER}/callback`,
		{ method: 'POST', body, origin: event.url.origin }
	);
	if (result.ok) {
		redirect(303, landingPath(result.data.return_to, { connected: PROVIDER }));
	}
	// Signed out while on Spotify's page: sign in again, then connect again.
	if (result.status === 401) redirect(303, '/login');
	redirect(
		303,
		landingPath(null, { error: result.code ?? 'connection_refused', provider: PROVIDER })
	);
};
