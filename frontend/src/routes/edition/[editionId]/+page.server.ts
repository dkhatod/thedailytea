import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = ({ cookies }) => {
	if (!cookies.get('tdt_session')) redirect(303, '/login');
	redirect(303, '/home');
};
