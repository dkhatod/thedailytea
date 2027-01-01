import { describe, expect, it } from 'vitest';
import { apiFetch, fieldFor, messageFor, postAuth } from './api';

interface Stubbed {
	event: Parameters<typeof postAuth>[0];
	init: RequestInit[];
	setCalls: Array<{ name: string; value: string; options: unknown }>;
}

function makeEvent(
	address: string | undefined,
	response: { status: number; body?: unknown; setCookie?: string; fail?: boolean }
): Stubbed {
	const init: RequestInit[] = [];
	const setCalls: Stubbed['setCalls'] = [];
	// Only the members `postAuth` touches are stubbed, so a structural stub cast
	// to the event type is fine here.
	const event = {
		fetch: async (_url: RequestInfo | URL, i?: RequestInit) => {
			init.push(i ?? {});
			if (response.fail) throw new TypeError('fetch failed');
			return new Response(JSON.stringify(response.body ?? {}), {
				status: response.status,
				headers: {
					'content-type': 'application/problem+json',
					...(response.setCookie ? { 'set-cookie': response.setCookie } : {})
				}
			});
		},
		url: new URL('https://tea.example/register'),
		request: new Request('https://tea.example/register'),
		cookies: {
			get: () => undefined,
			set: (name: string, value: string, options: unknown) =>
				setCalls.push({ name, value, options })
		},
		getClientAddress: () => address
	} as unknown as Parameters<typeof postAuth>[0];
	return { event, init, setCalls };
}

describe('postAuth', () => {
	it('sends the client address in x-forwarded-for', async () => {
		const { event, init } = makeEvent('203.0.113.7', { status: 201 });
		await postAuth(event, '/v1/signup', { username: 'a', password: 'b' });
		expect((init[0].headers as Record<string, string>)['x-forwarded-for']).toBe('203.0.113.7');
	});

	it('omits x-forwarded-for when the address is unknown', async () => {
		// An `undefined` value would stringify, and every anonymous client
		// would then share one rate-limit bucket on the API.
		const { event, init } = makeEvent(undefined, { status: 201 });
		await postAuth(event, '/v1/signup', {});
		expect(init[0].headers).not.toHaveProperty('x-forwarded-for');
	});

	it('forwards the session cookie from the API response', async () => {
		const { event, setCalls } = makeEvent('203.0.113.7', {
			status: 201,
			setCookie: 'tdt_session=abc; Max-Age=2592000; Path=/; HttpOnly; SameSite=lax'
		});
		const result = await postAuth(event, '/v1/signup', {});
		expect(result.ok).toBe(true);
		expect(setCalls).toEqual([
			{
				name: 'tdt_session',
				value: 'abc',
				options: { path: '/', httpOnly: true, secure: false, sameSite: 'lax', maxAge: 2592000 }
			}
		]);
	});

	it('maps a missing backend endpoint (404) to not_available', async () => {
		const { event } = makeEvent('203.0.113.7', { status: 404 });
		const result = await postAuth(event, '/v1/login', {});
		expect(result).toEqual({ ok: false, status: 404, code: 'not_available' });
	});

	it('maps a network failure to unavailable', async () => {
		const { event } = makeEvent('203.0.113.7', { status: 201, fail: true });
		const result = await postAuth(event, '/v1/signup', {});
		expect(result).toEqual({ ok: false, status: 503, code: 'unavailable' });
	});
});

describe('messageFor / fieldFor', () => {
	it('has a message for every code the API can return', () => {
		for (const code of [
			'validation_error',
			'invalid_username',
			'password_policy',
			'invalid_timezone',
			'username_taken',
			'signup_closed',
			'rate_limited',
			'not_available',
			'unavailable'
		]) {
			expect(messageFor(code)).not.toBe('Something went wrong. Try again.');
		}
	});

	it('maps codes to form fields', () => {
		expect(fieldFor('username_taken')).toBe('username');
		expect(fieldFor('rate_limited')).toBeUndefined();
	});

	it('has no email copy or field for the retired email error', () => {
		expect(messageFor('invalid_email')).toBe('Something went wrong. Try again.');
		expect(fieldFor('invalid_email')).toBeUndefined();
	});
});

describe('apiFetch', () => {
	function apiEvent(response: { status: number; body?: unknown }, session = 'tok') {
		const init: RequestInit[] = [];
		const event = {
			fetch: async (_url: RequestInfo | URL, i?: RequestInit) => {
				init.push(i ?? {});
				return new Response(JSON.stringify(response.body ?? {}), { status: response.status });
			},
			url: new URL('https://tea.example/home'),
			request: new Request('https://tea.example/home', {
				headers: { origin: 'https://tea.example' }
			}),
			cookies: { get: () => session }
		} as unknown as Parameters<typeof apiFetch>[0];
		return { event, init };
	}

	it('forwards the session cookie and the CSRF headers', async () => {
		const { event, init } = apiEvent({ status: 201, body: { alias: 'demo' } });
		const result = await apiFetch(event, '/v1/sources/substack', {
			method: 'POST',
			body: { handle_or_url: 'demo' }
		});
		expect(result).toEqual({ ok: true, status: 201, data: { alias: 'demo' } });
		const headers = init[0].headers as Record<string, string>;
		expect(headers.cookie).toBe('tdt_session=tok');
		expect(headers.origin).toBe('https://tea.example');
		expect(headers['x-forwarded-host']).toBe('tea.example');
		expect(headers['content-type']).toBe('application/json');
		expect(init[0].method).toBe('POST');
	});

	it('returns the problem code on failure', async () => {
		const { event } = apiEvent({ status: 422, body: { code: 'invalid_source' } });
		expect(await apiFetch(event, '/v1/sources/substack')).toEqual({
			ok: false,
			status: 422,
			code: 'invalid_source'
		});
	});

	it('reports a missing route as not available', async () => {
		const { event } = apiEvent({ status: 404, body: { detail: 'Not Found' } });
		const result = await apiFetch(event, '/v1/jobs/1');
		expect(result).toEqual({ ok: false, status: 404, code: 'not_available' });
		expect(messageFor('not_available')).toBe('This is not available yet.');
	});
});

describe('the message for a platform with no plugin', () => {
	it('is plain and names no code', () => {
		expect(messageFor('no_plugin')).toBe('No plugin found for that platform yet.');
	});
});

describe('the messages for a link that was checked and refused', () => {
	it('say what is wrong in plain words', () => {
		expect(messageFor('unsupported_source')).toContain('not a feed or a Substack we can read');
		expect(messageFor('source_not_found')).toContain('not found');
		expect(messageFor('source_empty')).toContain('no full articles');
		expect(messageFor('source_unreachable')).toContain('could not reach');
	});
});
