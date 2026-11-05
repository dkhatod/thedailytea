import type { RequestEvent } from '@sveltejs/kit';

/** Forward the browser origin and server-derived public host to the API's CSRF check. */
export function notebookMutationHeaders({ url, request }: Pick<RequestEvent, 'url' | 'request'>): Record<string, string> {
	const origin = request.headers.get('origin');
	return {
		'x-forwarded-host': url.host,
		...(origin ? { origin } : {})
	};
}
