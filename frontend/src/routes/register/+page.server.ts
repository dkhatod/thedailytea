import { fail, redirect } from '@sveltejs/kit';
import { fieldFor, messageFor, postAuth } from '../../lib/server/api';
import type { Actions } from './$types';

export const actions: Actions = {
	default: async (event) => {
		const form = await event.request.formData();
		const username = String(form.get('username') ?? '');
		const password = String(form.get('password') ?? '');
		const email = String(form.get('email') ?? '');
		const timezone = String(form.get('timezone') ?? '');

		// Blank optional fields are left out so the API applies its defaults.
		const result = await postAuth(event, '/v1/signup', {
			username,
			password,
			...(email.trim() && { email }),
			...(timezone.trim() && { timezone })
		});
		if (!result.ok) {
			// Echo back everything except the password.
			return fail(result.status >= 500 ? 502 : result.status, {
				message: messageFor(result.code),
				field: fieldFor(result.code),
				values: { username, email, timezone }
			});
		}
		redirect(303, '/onboarding');
	}
};
