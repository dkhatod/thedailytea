import { error } from '@sveltejs/kit';
import { accountFetch } from '../account.server';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = async (event) => {
	event.setHeaders({ 'cache-control': 'private, no-store' });
		const response = await accountFetch(event, '/avatar');
	if (!response.ok) error(response.status === 404 ? 404 : 502, 'Profile picture unavailable.');
	return new Response(response.body, { headers: {
		'content-type': 'image/png',

		'x-content-type-options': 'nosniff',
				'content-security-policy': "default-src 'none'; sandbox"
	} });
};
