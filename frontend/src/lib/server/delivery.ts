import type { RequestEvent } from '@sveltejs/kit';

const COOKIE = 'tdt_pending_delivery';

export function markDeliveryPending(event: Pick<RequestEvent, 'cookies' | 'url'>): void {
	event.cookies.set(COOKIE, '1', {
		path: '/home',
		httpOnly: true,
		sameSite: 'lax',
		secure: event.url.protocol === 'https:',
		maxAge: 300
	});
}

export function consumeDelivery(event: Pick<RequestEvent, 'cookies'>): boolean {
	const pending = event.cookies.get(COOKIE);
	if (pending !== undefined) event.cookies.delete(COOKIE, { path: '/home' });
	return pending === '1';
}
