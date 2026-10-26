import { beforeEach, describe, expect, it, vi } from 'vitest';
import { actions } from './+page.server';

const postAuth = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({ postAuth, messageFor: () => 'Invalid credentials' }));

function event(protocol = 'http:') {
	const form = new FormData();
	form.set('username', 'reader');
	form.set('password', 'test-password');
	return {
		url: new URL(`${protocol}//localhost/login`),
		request: new Request(`${protocol}//localhost/login`, { method: 'POST', body: form }),
		cookies: { set: vi.fn() }
	} as unknown as Parameters<NonNullable<typeof actions.default>>[0];
}

beforeEach(() => postAuth.mockReset());

describe('login delivery marker', () => {
	it.each(['http:', 'https:'])('sets a short-lived marker on successful onboarded login over %s', async (protocol) => {
		postAuth.mockResolvedValue({ ok: true, data: { onboarded: true } });
		const request = event(protocol);
		await expect(actions.default!(request)).rejects.toMatchObject({ status: 303, location: '/home' });
		expect(request.cookies.set).toHaveBeenCalledExactlyOnceWith('tdt_pending_delivery', '1', {
			path: '/home', httpOnly: true, sameSite: 'lax', secure: protocol === 'https:', maxAge: 300
		});
	});

	it('does not mark failed login', async () => {
		postAuth.mockResolvedValue({ ok: false, status: 401 });
		const request = event();
		expect(await actions.default!(request)).toMatchObject({ status: 401 });
		expect(request.cookies.set).not.toHaveBeenCalled();
	});

	it('sends unfinished accounts to onboarding without marking delivery', async () => {
		postAuth.mockResolvedValue({ ok: true, data: { onboarded: false } });
		const request = event();
		await expect(actions.default!(request)).rejects.toMatchObject({ status: 303, location: '/onboarding' });
		expect(request.cookies.set).not.toHaveBeenCalled();
	});
});
