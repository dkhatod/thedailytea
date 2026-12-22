import { beforeEach, describe, expect, it, vi } from 'vitest';
import { actions } from './+page.server';

const postAuth = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', async (importOriginal) => ({
	...(await importOriginal<typeof import('../../lib/server/api')>()),
	postAuth
}));

function event(fields: Record<string, string>) {
	const form = new FormData();
	for (const [key, value] of Object.entries(fields)) form.set(key, value);
	return {
		url: new URL('https://tea.example/register'),
		request: new Request('https://tea.example/register', { method: 'POST', body: form }),
		cookies: { set: vi.fn() }
	} as unknown as Parameters<NonNullable<typeof actions.default>>[0];
}

beforeEach(() => postAuth.mockReset());

describe('register action', () => {
	it('signs up with username, password and timezone only', async () => {
		postAuth.mockResolvedValue({ ok: true, status: 201 });
		const request = event({
			username: 'reader',
			password: 'correct horse battery',
			timezone: 'Europe/London'
		});
		await expect(actions.default!(request)).rejects.toMatchObject({ status: 303, location: '/onboarding' });
		expect(postAuth).toHaveBeenCalledExactlyOnceWith(request, '/v1/signup', {
			username: 'reader',
			password: 'correct horse battery',
			timezone: 'Europe/London'
		});
	});

	it('does not forward a legacy email field to the API', async () => {
		postAuth.mockResolvedValue({ ok: true, status: 201 });
		const request = event({
			username: 'reader',
			password: 'correct horse battery',
			email: 'old@example.com'
		});
		await expect(actions.default!(request)).rejects.toMatchObject({ status: 303, location: '/onboarding' });
		const body = postAuth.mock.calls[0][2] as Record<string, unknown>;
		expect(body).not.toHaveProperty('email');
	});

	it('echoes failed signup values without email', async () => {
		postAuth.mockResolvedValue({ ok: false, status: 422, code: 'invalid_username' });
		const request = event({
			username: 'x',
			password: 'correct horse battery',
			timezone: 'Europe/London'
		});
		const result = await actions.default!(request);
		expect(result).toMatchObject({
			status: 422,
			data: { field: 'username', values: { username: 'x', timezone: 'Europe/London' } }
		});
		const values = (result as { data?: { values?: Record<string, unknown> } }).data?.values;
		expect(values).toEqual({ username: 'x', timezone: 'Europe/London' });
	});
});
