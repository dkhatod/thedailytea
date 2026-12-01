import { describe, expect, it, vi } from 'vitest';
import { actions, load } from './+page.server';

const PROFILE = '3c865e07-e43b-4504-a476-47fec4ec9b8a';

function json(body: unknown, status = 200): Response {
	return new Response(JSON.stringify(body), {
		status,
		headers: { 'content-type': 'application/json' }
	});
}

const SETUP = {
	'/v1/onboarding/paper': { profile_id: PROFILE, name: 'My paper' },
	[`/v1/profiles/${PROFILE}/sources`]: [],
	[`/v1/profiles/${PROFILE}/schedule`]: { days: [1, 2, 3, 4, 5], time: '07:00', timezone: 'UTC' },
	'/v1/onboarding/catalog': [],
	'/v1/plugins': [{ id: 'youtube', name: 'YouTube', version: '1', config_schema: {} }],
	'/v1/connections/providers': [{ provider: 'spotify', configured: true }],
	'/v1/connections': []
};

/** An event whose API answers by path; it records every call. */
function event(search: string, body?: FormData, responses: Record<string, unknown> = SETUP) {
	const calls: Array<{ path: string; method: string; body: unknown }> = [];
	const fetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
		const { pathname } = new URL(String(input));
		calls.push({
			path: pathname,
			method: init?.method ?? 'GET',
			body: init?.body ? JSON.parse(String(init.body)) : null
		});
		const answer = responses[pathname];
		return answer === undefined ? json({ code: 'not_found' }, 404) : json(answer);
	});
	const url = new URL(`http://localhost/onboarding${search}`);
	return {
		calls,
		event: {
			fetch,
			cookies: { get: () => 'session-token', set: vi.fn() },
			request: body ? new Request(url, { method: 'POST', body }) : new Request(url),
			url
		} as never
	};
}

describe('setup steps on the server', () => {
	it('opens on the sources step, with Spotify and the schedule loaded', async () => {
		const data = (await load(event('').event)) as Record<string, unknown>;
		expect(data).toMatchObject({
			stage: 'welcome',
			step: 'sources',
			place: { number: 1, total: 3 },
			providers: [{ provider: 'spotify', configured: true }],
			connections: [],
			schedule: { time: '07:00' }
		});
	});

	it('reads the step from the address and ignores anything else', async () => {
		expect(await load(event('?step=delivery').event)).toMatchObject({ step: 'delivery' });
		expect(await load(event('?step=../../x').event)).toMatchObject({ step: 'sources' });
	});

	it('opens a plugin’s setup card inside the sources step', async () => {
		const data = await load(event('?step=sources&setup=youtube&link=https%3A%2F%2Fyoutube.com%2F%40x').event);
		expect(data).toMatchObject({
			setupPlugin: { id: 'youtube' },
			setupLink: 'https://youtube.com/@x'
		});
		// Not for a plugin that is not loaded, and not on another step.
		expect(await load(event('?setup=nope').event)).toMatchObject({ setupPlugin: null });
		expect(await load(event('?step=review&setup=youtube').event)).toMatchObject({
			setupPlugin: null
		});
	});

	it('shows the return from Spotify on the step that started it', async () => {
		const data = await load(event('?step=sources&connected=spotify').event);
		expect(data).toMatchObject({ notice: { kind: 'connected' } });
	});
});

describe('the delivery step', () => {
	function form(fields: Array<[string, string]>) {
		const body = new FormData();
		for (const [key, value] of fields) body.append(key, value);
		return body;
	}

	it('saves the days and time on the paper, then goes to the review', async () => {
		const { event: request, calls } = event(
			'?step=delivery',
			form([['profile_id', PROFILE], ['day', '6'], ['day', '7'], ['time', '09:30']]),
			{ ...SETUP, [`/v1/profiles/${PROFILE}/schedule`]: { days: [6, 7], time: '09:30' } }
		);
		await expect(actions.saveDelivery(request)).rejects.toMatchObject({
			status: 303,
			location: '/onboarding?step=review'
		});
		expect(calls).toContainEqual({
			path: `/v1/profiles/${PROFILE}/schedule`,
			method: 'PUT',
			body: { days: [6, 7], time: '09:30' }
		});
	});

	it('asks for at least one day, and saves nothing', async () => {
		const { event: request, calls } = event(
			'?step=delivery',
			form([['profile_id', PROFILE], ['time', '09:30']])
		);
		expect(await actions.saveDelivery(request)).toMatchObject({
			status: 400,
			data: { action: 'saveDelivery', message: 'Pick at least one day.' }
		});
		expect(calls).toEqual([]);
	});

	it('refuses a paper id that is not one', async () => {
		const { event: request, calls } = event(
			'?step=delivery',
			form([['profile_id', '../me'], ['day', '1'], ['time', '07:00']])
		);
		expect(await actions.saveDelivery(request)).toMatchObject({ status: 400 });
		expect(calls).toEqual([]);
	});
});
