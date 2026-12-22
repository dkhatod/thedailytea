import { error, redirect, type RequestEvent } from '@sveltejs/kit';
import { messageFor } from '../../lib/server/api';

export interface Account {
	id: string; username: string; timezone: string; role: string; onboarded: boolean; avatar_url: string | null;
}
export const MAX_AVATAR_BYTES = 2 * 1024 * 1024;
type Event = Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>;
const privateEvents = new WeakSet<object>();

export function prepareAccount(event: Pick<RequestEvent, 'setHeaders' | 'request' | 'url'>, mutation = false) {
	// Actions and load receive different event wrappers for the same request.
	if (!privateEvents.has(event.request)) {
		event.setHeaders({ 'cache-control': 'private, no-store' });
		privateEvents.add(event.request);
	}
	if (mutation && event.request.headers.get('origin') !== event.url.origin) {
		error(403, 'Submit this form from this site.');
	}
}

/** Route-local extension of apiFetch for PATCH, DELETE and binary responses. */
export async function accountFetch(event: Event, path = '', init: RequestInit = {}) {
	const session = event.cookies.get('tdt_session');
	if (!session) redirect(303, '/login');
	const origin = event.request.headers.get('origin');
	if (init.method && init.method !== 'GET' && origin !== event.url.origin) {
		error(403, 'Submit this form from this site.');
	}
	const headers = new Headers(init.headers);
	headers.set('cookie', `tdt_session=${session}`);
	headers.set('x-forwarded-host', event.url.host);
	if (origin) headers.set('origin', origin);
	let response: Response;
	try {
		response = await event.fetch(`${process.env.INTERNAL_API_URL ?? 'http://localhost:8000'}/v1/account${path}`, { ...init, headers, redirect: 'error' });
	} catch {
		return new Response(JSON.stringify({ code: 'unavailable' }), { status: 503 });
	}
	if (response.status === 401) {
			let wrongPassword = false;
			if (path === '/password') {
				try { wrongPassword = (await response.clone().json()).code === 'invalid_credentials'; } catch { /* An expired session still redirects. */ }
			}
			if (!wrongPassword) redirect(303, '/login');
		}
	return response;
}

export async function accountMessage(response: Response) {
	let code: string | undefined;
	try { code = (await response.json()).code; } catch { /* Non-JSON upstream failure. */ }
	if (code === 'invalid_avatar') return 'Choose a non-interlaced, 8-bit RGB or RGBA PNG, no larger than 1024 × 1024 pixels.';
	if (code === 'avatar_too_large') return 'The PNG must be 2 MiB or smaller.';
	if (code === 'invalid_credentials') return 'Your current password is not correct.';
	return messageFor(code);
}

export function publicAccount(account: Account): Account {
	return { ...account, avatar_url: account.avatar_url ? '/account/avatar' : null };
}
