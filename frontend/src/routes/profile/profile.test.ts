import { describe, expect, it, vi } from 'vitest';
import { render } from 'svelte/server';
import Profile from './+page.svelte';
import { actions, load } from './+page.server';
import { GET } from './avatar/+server';
import { accountFetch, prepareProfile } from './account.server';

const account = { id: 'user', username: 'reader', timezone: 'UTC', role: 'user', onboarded: true, avatar_url: '/v1/me/avatar' };
function event(fields: Record<string, string | Blob> = {}, response = new Response(null, { status: 204 }), origin = 'https://tea.example') {
	const data = new FormData();
	for (const [key, value] of Object.entries(fields)) data.set(key, value);
	return {
		url: new URL('https://tea.example/profile'),
		request: new Request('https://tea.example/profile', { method: 'POST', headers: { origin }, body: data }),
		cookies: { get: vi.fn(() => 'session'), delete: vi.fn(), set: vi.fn() },
		fetch: vi.fn(async () => response), setHeaders: vi.fn(), getClientAddress: () => '127.0.0.1'
	} as unknown as Parameters<typeof load>[0];
}
const actionEvent = (e: ReturnType<typeof event>) => e as Parameters<typeof actions.account>[0];

describe('profile', () => {
	it('sets private headers once across action/load wrappers for the same request', () => {
		const e = event();
		prepareProfile(e, true);
		prepareProfile({ ...e });
		expect(e.setHeaders).toHaveBeenCalledExactlyOnceWith({ 'cache-control': 'private, no-store' });
	});
	it('checks origin before parsing or locally rejecting action fields', async () => {
		for (const action of [actions.account, actions.password, actions.avatar, actions.removeAvatar, actions.logout]) {
			const e = event({}, undefined, 'https://evil.example');
			await expect(action(actionEvent(e))).rejects.toMatchObject({ status: 403 });
			expect(e.fetch).not.toHaveBeenCalled();
			expect(e.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
		}
	});
	it('requires authentication', async () => {
		const e = event(); vi.mocked(e.cookies.get).mockReturnValue(undefined);
		await expect(load(e)).rejects.toMatchObject({ status: 303, location: '/login' });
		expect(e.fetch).not.toHaveBeenCalled();
	});
	it('maps the internal avatar URL to the private proxy', async () => {
		const e = event({}, Response.json(account));
		expect(await load(e)).toMatchObject({ account: { avatar_url: '/profile/avatar' } });
		expect(e.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
	});
	it('saves account details through PATCH with session and CSRF headers', async () => {
		const e = event({ username: 'new_reader', timezone: 'Europe/London' }, Response.json(account));
		expect(await actions.account(actionEvent(e))).toMatchObject({ success: 'Account details saved.' });
		const [url, init] = vi.mocked(e.fetch).mock.calls[0];
		expect(String(url)).toMatch(/\/v1\/me$/);
		expect(init?.method).toBe('PATCH');
		expect(JSON.parse(init?.body as string)).toEqual({ username: 'new_reader', timezone: 'Europe/London' });
		const headers = new Headers(init?.headers);
		expect(headers.get('cookie')).toBe('tdt_session=session');
		expect(headers.get('origin')).toBe('https://tea.example');
		expect(headers.get('x-forwarded-host')).toBe('tea.example');
	});
	it('rejects foreign or missing origins before forwarding mutations', async () => {
		for (const origin of ['https://other.example', '']) {
			const e = event({}, undefined, origin);
			await expect(accountFetch(e, '', { method: 'DELETE' })).rejects.toMatchObject({ status: 403 });
			expect(e.fetch).not.toHaveBeenCalled();
		}
	});
	it('retains only non-secret account values on API errors', async () => {
		const e = event({ username: 'taken', timezone: 'UTC' }, Response.json({ code: 'username_taken' }, { status: 409 }));
		expect(await actions.account(actionEvent(e))).toMatchObject({ status: 409, data: { message: 'That username is taken. Try another.', values: { username: 'taken', timezone: 'UTC' } } });
	});
	it('rejects mismatched and short passwords without returning secrets', async () => {
		for (const fields of [
			{ current_password: 'secret', new_password: 'long-new-password', confirm_password: 'different' },
			{ current_password: 'secret', new_password: 'short', confirm_password: 'short' }
		]) {
			const e = event(fields);
			const result = await actions.password(actionEvent(e));
			expect(result).toMatchObject({ status: 400 });
			expect(JSON.stringify(result)).not.toContain('secret');
			expect(e.fetch).not.toHaveBeenCalled();
		}
	});
	it('changes passwords without forwarding confirmation or returning passwords', async () => {
		const e = event({ current_password: 'old-secret', new_password: 'a-long-new-password', confirm_password: 'a-long-new-password' });
		const result = await actions.password(actionEvent(e));
		expect(result).toMatchObject({ success: expect.stringContaining('other sessions') });
		expect(JSON.parse(vi.mocked(e.fetch).mock.calls[0][1]?.body as string)).toEqual({ current_password: 'old-secret', new_password: 'a-long-new-password' });
		expect(JSON.stringify(result)).not.toContain('old-secret');
	});
	it('shows a wrong-current-password error without treating it as an expired session', async () => {
			const e = event({ current_password: 'wrong', new_password: 'a-long-new-password', confirm_password: 'a-long-new-password' }, Response.json({ code: 'invalid_credentials' }, { status: 401 }));
			expect(await actions.password(actionEvent(e))).toMatchObject({ status: 401, data: { message: 'Your current password is not correct.' } });
			await expect(accountFetch(event({}, Response.json({ code: 'session_expired' }, { status: 401 })), '/password', { method: 'POST' })).rejects.toMatchObject({ location: '/login' });
		});
		it('forwards uploaded PNG bytes, not multipart', async () => {
		const bytes = new Uint8Array([137, 80, 78, 71, 13, 10, 26, 10]);
		const e = event({ avatar: new Blob([bytes], { type: 'image/png' }) });
		expect(await actions.avatar(actionEvent(e))).toMatchObject({ success: 'Profile picture saved.' });
		const init = vi.mocked(e.fetch).mock.calls[0][1];
		expect(init?.method).toBe('PUT');
		expect(new Headers(init?.headers).get('content-type')).toBe('image/png');
		expect(new Uint8Array(init?.body as ArrayBuffer)).toEqual(bytes);
	});
	it('rejects missing, oversized and non-PNG fallback files locally', async () => {
		for (const fields of [{} as Record<string, string | Blob>, { avatar: new Blob(['jpeg'], { type: 'image/jpeg' }) }, { avatar: new Blob([new Uint8Array(2 * 1024 * 1024 + 1)], { type: 'image/png' }) }]) {
			const e = event(fields);
			expect(await actions.avatar(actionEvent(e))).toHaveProperty('status');
			expect(e.fetch).not.toHaveBeenCalled();
		}
	});
	it('removes the avatar with DELETE', async () => {
		const e = event();
		expect(await actions.removeAvatar(actionEvent(e))).toMatchObject({ success: 'Profile picture removed.' });
		expect(vi.mocked(e.fetch).mock.calls[0][1]?.method).toBe('DELETE');
	});
	it('proxies PNG privately and preserves missing-avatar 404', async () => {
		const e = event({}, new Response(new Uint8Array([1, 2, 3])));
		const response = await GET(e as unknown as Parameters<typeof GET>[0]);
		expect(e.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
		expect(response.headers.get('content-type')).toBe('image/png');
		expect(new Uint8Array(await response.arrayBuffer())).toEqual(new Uint8Array([1, 2, 3]));
		const missing = event({}, new Response(null, { status: 404 }));
				await expect(GET(missing as unknown as Parameters<typeof GET>[0])).rejects.toMatchObject({ status: 404 });
				expect(missing.setHeaders).toHaveBeenCalledWith({ 'cache-control': 'private, no-store' });
	});
	it('logs out through the backend before clearing the browser cookie', async () => {
		const e = event();
		await expect(actions.logout(actionEvent(e))).rejects.toMatchObject({ status: 303, location: '/login' });
		expect(e.cookies.delete).toHaveBeenCalledWith('tdt_session', { path: '/' });
		expect(String(vi.mocked(e.fetch).mock.calls[0][0])).toMatch(/\/v1\/logout$/);
	});
	it('renders navigation and progressive forms without paper controls', () => {
		const html = render(Profile, { props: { params: {}, data: { account: { ...account, avatar_url: '/profile/avatar' } }, form: null } }).body;
		for (const path of ['/home', '/archive', '/profile', '/sources']) expect(html).toContain(`href="${path}"`);
		for (const name of ['current_password', 'new_password', 'confirm_password', 'username', 'timezone', 'avatar']) expect(html).toContain(`name="${name}"`);
		expect(html).toContain('multipart/form-data');
		expect(html).not.toContain('/v1/');
		expect(html).not.toContain('paper switcher');
	});
});
