import { error } from '@sveltejs/kit';
import { pictureProxy } from '#lib/server/pictureProxy.js';
import type { RequestHandler } from './$types';

/**
 * One picture of one of the reader's own items, at one width (ADR-0090 §2, §4).
 *
 * The browser never calls FastAPI. The url is checked again by the internal route against the
 * item's own stored payload, so this route passing a url on cannot widen what is reachable.
 */
export const GET: RequestHandler = (event) => {
	const url = event.url.searchParams.get('url');
	if (!url || url.length > 2048) error(400, 'invalid picture url');
	const width = Number(event.params.width);
	if (!Number.isInteger(width) || width < 1 || width > 20_000) error(400, 'invalid width');
	const digest = event.url.searchParams.get('digest');
	if (digest && !/^[0-9a-f]{64}$/.test(digest)) error(400, 'invalid picture digest');
	const item = encodeURIComponent(event.params.item);
	const transform = event.url.searchParams.get('transform');
	const artifact = event.url.searchParams.get('artifact');
	const derived =
		transform && artifact
			? `&transform=${encodeURIComponent(transform)}&artifact=${encodeURIComponent(artifact)}`
			: '';
	const bound = digest ? `&digest=${digest}` : '';
	return pictureProxy(
		event,
		`/v1/items/${item}/picture?url=${encodeURIComponent(url)}&width=${width}${derived}${bound}`
	);
};
