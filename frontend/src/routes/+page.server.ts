import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ cookies }) => {
	// Presence only. The API validates the session once it has an endpoint to ask.
	redirect(303, cookies.get('tdt_session') ? '/home' : '/login');
};
