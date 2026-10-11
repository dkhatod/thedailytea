import { redirect } from '@sveltejs/kit';
import { postAuth } from '../../lib/server/api';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = ({ cookies }) => {
	// Presence only. The API validates the session once it has an endpoint to ask.
	if (!cookies.get('tdt_session')) redirect(303, '/login');
};

export const actions: Actions = {
	logout: async (event) => {
		// The API revokes the session and answers with a cookie that clears it.
		await postAuth(event, '/v1/logout', null);
		// Drop it here too, so an unreachable API does not leave the user looking signed in.
		event.cookies.delete('tdt_session', { path: '/' });
		redirect(303, '/login');
	}
};
