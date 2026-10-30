import { fail, redirect } from '@sveltejs/kit';
import { markDeliveryPending } from '../../lib/server/delivery';
import { messageFor, postAuth } from '../../lib/server/api';
import type { Actions } from './$types';

export const actions: Actions = {
	default: async (event) => {
		const form = await event.request.formData();
		const username = String(form.get('username') ?? '');
		const password = String(form.get('password') ?? '');

		const result = await postAuth(event, '/v1/login', { username, password });
		if (!result.ok) {
			return fail(result.status >= 500 ? 502 : result.status, {
				message: messageFor(result.code),
				values: { username }
			});
		}
		// A user who has not finished onboarding goes back to it.
		if (result.data?.onboarded === false) redirect(303, '/onboarding');
				markDeliveryPending(event);
				redirect(303, '/home');
	}
};
