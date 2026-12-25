import { error } from '@sveltejs/kit';
import { pictureProxy } from '#lib/server/pictureProxy.js';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = (event) => {
	const edition = event.params.id;
	const digest = event.params.digest;
	if (!/^[0-9a-f-]{36}$/i.test(edition)) error(400, 'invalid edition id');
	if (!/^[0-9a-f]{64}(?:\.webp)?$/i.test(digest)) error(400, 'invalid picture digest');
	return pictureProxy(
		event,
		`/v1/editions/${encodeURIComponent(edition)}/pictures/${encodeURIComponent(digest)}`
	);
};
