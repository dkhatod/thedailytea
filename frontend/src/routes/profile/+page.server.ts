import { error, fail, redirect } from '@sveltejs/kit';
import { postAuth, messageFor } from '../../lib/server/api';
import { accountFetch, accountMessage, MAX_AVATAR_BYTES, prepareProfile, publicAccount, type Account } from './account.server';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	prepareProfile(event);
	const response = await accountFetch(event);
	if (!response.ok) error(502, await accountMessage(response));
	return { account: publicAccount(await response.json() as Account) };
};

export const actions = {
	account: async (event) => {
			prepareProfile(event, true);
		const form = await event.request.formData();
		const values = { username: String(form.get('username') ?? '').trim(), timezone: String(form.get('timezone') ?? '').trim() };
		if (!values.username || !values.timezone) return fail(400, { section: 'account', message: 'Enter a username and timezone.', values });
		const response = await accountFetch(event, '', { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify(values) });
		if (!response.ok) return fail(response.status >= 500 ? 502 : response.status, { section: 'account', message: await accountMessage(response), values });
		return { section: 'account', success: 'Account details saved.' };
	},
	password: async (event) => {
			prepareProfile(event, true);
		const form = await event.request.formData();
		const current = String(form.get('current_password') ?? '');
		const password = String(form.get('new_password') ?? '');
		const confirm = String(form.get('confirm_password') ?? '');
		if (!current) return fail(400, { section: 'password', message: 'Enter your current password.' });
		if (password !== confirm) return fail(400, { section: 'password', message: 'The new passwords do not match.' });
		if (password.length < 12 || password.length > 1024) return fail(400, { section: 'password', message: 'Use 12 to 1024 characters for your new password.' });
		const response = await accountFetch(event, '/password', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ current_password: current, new_password: password }) });
		if (!response.ok) return fail(response.status >= 500 ? 502 : response.status, { section: 'password', message: await accountMessage(response) });
		return { section: 'password', success: 'Password changed. Your other sessions have been signed out.' };
	},
	avatar: async (event) => {
			prepareProfile(event, true);
		const form = await event.request.formData();
		const file = form.get('avatar');
		if (!file || typeof file === 'string' || !file.size) return fail(400, { section: 'avatar', message: 'Choose an image first.' });
		if (file.size > MAX_AVATAR_BYTES) return fail(413, { section: 'avatar', message: 'The PNG must be 2 MiB or smaller.' });
		if (file.type !== 'image/png') return fail(400, { section: 'avatar', message: 'Choose a PNG. With JavaScript enabled, JPEG and WebP images are converted automatically.' });
		const response = await accountFetch(event, '/avatar', { method: 'PUT', headers: { 'content-type': 'image/png' }, body: await file.arrayBuffer() });
		if (!response.ok) return fail(response.status >= 500 ? 502 : response.status, { section: 'avatar', message: await accountMessage(response) });
		return { section: 'avatar', success: 'Profile picture saved.' };
	},
	removeAvatar: async (event) => {
			prepareProfile(event, true);
		const response = await accountFetch(event, '/avatar', { method: 'DELETE' });
		if (!response.ok) return fail(response.status >= 500 ? 502 : response.status, { section: 'avatar', message: await accountMessage(response) });
		return { section: 'avatar', success: 'Profile picture removed.' };
	},
	logout: async (event) => {
			prepareProfile(event, true);
		if (event.request.headers.get('origin') !== event.url.origin) error(403, 'Submit this form from this site.');
		const result = await postAuth(event, '/v1/logout', null);
		if (!result.ok && result.status !== 401) return fail(502, { section: 'logout', message: messageFor(result.code) });
		event.cookies.delete('tdt_session', { path: '/' });
		redirect(303, '/login');
	}
} satisfies Actions;
