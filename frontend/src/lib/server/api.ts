/**
 * Calls from SvelteKit to FastAPI (docs/auth-and-api.md §5). The browser never
 * talks to FastAPI: these run on the server, on the internal network.
 */
import type { RequestEvent } from '@sveltejs/kit';
import type { FieldError } from '../settings/validate';
import { parseSetCookie } from './cookies';

export interface AuthResult {
	ok: boolean;
	status: number;
	/** Stable `code` from the problem+json body. */
	code?: string;
	/** JSON body of a successful response, if it had one. */
	data?: Record<string, unknown>;
}

const MESSAGES: Record<string, string> = {
	invalid_username:
		'Usernames are at least 3 characters: lowercase letters, digits and underscores. "admin" is reserved.',
	password_policy: 'Passwords must be 12 to 1024 characters.',
	invalid_email: 'Enter an email address like name@example.com, or leave it blank.',
	invalid_timezone: 'That timezone is not recognised. Use a name like Europe/London.',
	username_taken: 'That username is taken. Try another.',
	signup_closed: 'This instance is not accepting sign-ups.',
	rate_limited: 'Too many attempts. Wait a while and try again.',
	invalid_credentials: 'Wrong username or password.',
	validation_error: 'Check the form and try again.',
	unavailable: 'The server could not be reached. Try again soon.',
	not_available: 'This is not available yet.',
	invalid_source:
		'That is not a source we can follow. Use a Substack handle like "astralcodexten", or a link to a feed.',
	no_plugin: 'No plugin found for that platform yet.',
	unsupported_source:
		'That link is not a feed or a Substack we can read. Check it, or paste the feed\u2019s own address.',
	source_empty:
		'That feed only lists headlines and links, with no full articles to print, so it would add nothing to your paper.',
	source_not_found: 'That address was not found. Check it and try again.',
	source_unreachable: 'We could not reach that address. Check it and try again.',
	not_found: 'That was not found.',
	invalid_settings: 'Some settings are not valid. Fix the fields marked below.',
	invalid_config: 'That city is not valid. Use lowercase letters, like blacksburg.',
	invalid_json: 'The JSON is not valid. It must be one object, like {"name": "value"}.',
	settings_unavailable:
		'Settings for this source are not available yet. Start the worker, then try again.',
	secrets_unreadable: 'Stored secrets for this source cannot be read. Ask the instance admin.',
	session_expired: 'Your session expired. Sign in again.',
	session_revoked: 'You are signed out. Sign in again.',
	provider_not_configured: 'That is not set up on this instance. Ask whoever runs it.',
	provider_unavailable: 'That service could not be reached. Try again in a little while.',
	needs_reconnect: 'That connection needs to be connected again.'
};

export function messageFor(code: string | undefined): string {
	return (code && MESSAGES[code]) || 'Something went wrong. Try again.';
}

/** The form field a code is about, so the page can mark it invalid. */
export function fieldFor(code: string | undefined): string | undefined {
	switch (code) {
		case 'invalid_username':
		case 'username_taken':
			return 'username';
		case 'password_policy':
			return 'password';
		case 'invalid_email':
			return 'email';
		case 'invalid_timezone':
			return 'timezone';
		default:
			return undefined;
	}
}

/**
 * POST JSON to an auth endpoint. On success, copies the API's `Set-Cookie`
 * headers onto the browser response unchanged, which is how the session starts.
 */
export async function postAuth(
	event: Pick<RequestEvent, 'fetch' | 'cookies' | 'getClientAddress' | 'url' | 'request'>,
	path: string,
	body: Record<string, unknown> | null = {}
): Promise<AuthResult> {
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	let response: Response;
	try {
		// The session cookie goes to the API only when the browser sent one. The
		// API reads it to revoke the session on logout, and to replace it on login.
		const session = event.cookies.get('tdt_session');
		// Only when known: an `undefined` value would stringify, and every
		// anonymous client would then share one rate-limit bucket on the API.
		const address = event.getClientAddress();
		response = await event.fetch(`${base}${path}`, {
			method: 'POST',
			headers: {
				'content-type': 'application/json',
				...(session ? { cookie: `tdt_session=${session}` } : {}),
				// The API throttles by this address. It reads the last entry.
				...(address ? { 'x-forwarded-for': address } : {}),
				// The API checks these for CSRF (docs/auth-and-api.md §1). The browser's
				// own Origin is passed on, and the host it used, not the internal one.
				'x-forwarded-host': event.url.host,
				...(event.request.headers.get('origin')
					? { origin: event.request.headers.get('origin') as string }
					: {})
			},
			body: body === null ? undefined : JSON.stringify(body)
		});
	} catch {
		return { ok: false, status: 503, code: 'unavailable' };
	}

	if (response.ok) {
		for (const header of response.headers.getSetCookie()) {
			const cookie = parseSetCookie(header);
			if (cookie) event.cookies.set(cookie.name, cookie.value, cookie.options);
		}
		let data: Record<string, unknown> | undefined;
		try {
			data = (await response.json()) as Record<string, unknown>;
		} catch {
			// 204 has no body.
		}
		return { ok: true, status: response.status, data };
	}

	let code: string | undefined;
	try {
		code = ((await response.json()) as { code?: string }).code;
	} catch {
		// Not problem+json (a proxy error page, say). Fall back on the status.
	}
	if (!code && (response.status === 404 || response.status === 405)) code = 'not_available';
	return { ok: false, status: response.status, code };
}

export type ApiResult<T> =
	| { ok: true; status: number; data: T }
	| { ok: false; status: number; code?: string; errors?: FieldError[] };

/**
 * Call the API as the signed-in user. Forwards the session cookie and, for the
 * API's CSRF check, the browser's Origin and the host it used — the same
 * headers `postAuth` sends. `body` makes it a JSON request.
 */
export async function apiFetch<T>(
	event: Pick<RequestEvent, 'fetch' | 'cookies' | 'url' | 'request'>,
	path: string,
	init: {
		method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
		body?: Record<string, unknown>;
		ifNoneMatch?: '*';
		appearanceToken?: string;
		weatherToken?: string;
		/**
		 * The Origin to send when the browser sent none: a top-level GET (the
		 * return from Spotify) carries no Origin, but the API's CSRF check wants
		 * one on a POST. Only a route that is not itself a form post may set it,
		 * and it must be this site's own origin.
		 */
		origin?: string;
	} = {}
): Promise<ApiResult<T>> {
	const base = process.env.INTERNAL_API_URL ?? 'http://localhost:8000';
	const session = event.cookies.get('tdt_session');
	const origin = event.request.headers.get('origin') ?? init.origin ?? null;
	let response: Response;
	try {
		response = await event.fetch(`${base}${path}`, {
			method: init.method ?? 'GET',
			headers: {
				...(init.body ? { 'content-type': 'application/json' } : {}),
				...(session ? { cookie: `tdt_session=${session}` } : {}),
				'x-forwarded-host': event.url.host,
				...(init.ifNoneMatch ? { 'if-none-match': init.ifNoneMatch } : {}),
				...(init.appearanceToken ? { 'x-appearance-token': init.appearanceToken } : {}),
				...(init.weatherToken ? { 'x-weather-token': init.weatherToken } : {}),
				...(origin ? { origin } : {})
			},
			body: init.body ? JSON.stringify(init.body) : undefined
		});
	} catch {
		return { ok: false, status: 503, code: 'unavailable' };
	}
	if (response.ok) {
		let data: unknown = null;
		try {
			data = await response.json();
		} catch {
			// 204 has no body.
		}
		return { ok: true, status: response.status, data: data as T };
	}
	let code: string | undefined;
	let errors: FieldError[] | undefined;
	try {
		const problem = (await response.json()) as {
			code?: string;
			errors?: unknown;
		};
		code = problem.code;
		errors = fieldErrors(problem.errors);
	} catch {
		// Not problem+json.
	}
	if (!code && (response.status === 404 || response.status === 405)) code = 'not_available';
	return { ok: false, status: response.status, code, errors };
}

/** The problem+json `errors` list, kept only when it has the `{field, code}` shape. */
function fieldErrors(raw: unknown): FieldError[] | undefined {
	if (!Array.isArray(raw)) return undefined;
	return raw
		.filter(
			(e): e is FieldError =>
				!!e && typeof e === 'object' && typeof e.field === 'string' && typeof e.code === 'string'
		)
		.map((e) => ({ field: e.field, code: e.code }));
}
