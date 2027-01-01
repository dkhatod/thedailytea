/**
 * Connected accounts on the sources page (docs/plugins.md): what the Spotify card
 * shows for this user, and the plain sentences for the ways a sign-in can end.
 * Pure: the page and the callback route share it, and it is tested on its own.
 */
import type { Connection, ProviderStatus } from './types';

/** The state a provider's card is in for this user. */
export type CardState =
	/** The page does not have the data (setup page): point at Sources. */
	| { kind: 'elsewhere' }
	/** The instance has no app registered for this provider: Connect is not offered. */
	| { kind: 'not_set_up' }
	/** Nothing connected yet. */
	| { kind: 'connect' }
	/** One or more accounts, each connected or needing a reconnect. */
	| { kind: 'accounts'; accounts: Connection[] };

/**
 * Which card to draw. `connections` and `providers` are null or undefined where
 * they were not loaded or could not be read; an empty list is a real answer
 * (nothing connected).
 */
export function cardState(
	provider: string,
	providers: ProviderStatus[] | null | undefined,
	connections: Connection[] | null | undefined
): CardState {
	if (!providers || !connections) return { kind: 'elsewhere' };
	if (!providers.some((entry) => entry.provider === provider && entry.configured)) {
		return { kind: 'not_set_up' };
	}
	const accounts = connections.filter((connection) => connection.provider === provider);
	return accounts.length === 0 ? { kind: 'connect' } : { kind: 'accounts', accounts };
}

/** The source's display name: "Spotify · Ada". The API takes at most 100 characters. */
export function connectedSourceName(label: string, displayName: string): string {
	return `${label} · ${displayName}`.slice(0, 100);
}

/** What the page says after the callback. `connected` is the provider just connected. */
export interface ConnectNotice {
	kind: 'connected' | 'error';
	message: string;
}

const PROVIDER_NAMES: Record<string, string> = { spotify: 'Spotify' };

export function providerName(provider: string): string {
	return PROVIDER_NAMES[provider] ?? provider;
}

/** The plain sentence for a callback that did not connect. Unknown codes get a safe default. */
export function connectErrorMessage(code: string | null | undefined, provider = 'spotify'): string {
	const name = providerName(provider);
	switch (code) {
		case 'invalid_state':
			return `That ${name} sign-in expired or was already used. Press Connect ${name} to start again.`;
		case 'connection_refused':
			return `${name} did not connect: the sign-in was cancelled or ${name} refused it. Press Connect ${name} to try again.`;
		case 'provider_unavailable':
			return `${name} could not be reached. Try again in a little while.`;
		case 'provider_not_configured':
			return `${name} is not set up on this instance. Ask whoever runs it.`;
		case 'needs_reconnect':
			return `Your ${name} connection needs to be connected again.`;
		case 'not_found':
			return `That ${name} connection was not found.`;
		default:
			return `${name} did not connect. Try again.`;
	}
}

/**
 * The notice the sources page shows for `?connected=` / `?connect_error=`, or
 * null. Anything that is not a known provider is ignored: the query string is
 * user-editable, and it must not put arbitrary text on the page.
 */
export function noticeFromQuery(params: URLSearchParams): ConnectNotice | null {
	const connected = params.get('connected');
	if (connected && connected in PROVIDER_NAMES) {
		return { kind: 'connected', message: `${providerName(connected)} is connected.` };
	}
	const failed = params.get('connect_error');
	if (failed !== null) {
		const provider = params.get('provider') ?? 'spotify';
		return {
			kind: 'error',
			message: connectErrorMessage(failed, provider in PROVIDER_NAMES ? provider : 'spotify')
		};
	}
	return null;
}

/**
 * Where the callback sends the browser once the API has finished. `returnTo`
 * comes from the API, but the redirect is validated again here: a path on this
 * site, never `//host` or a backslash form. The result carries the notice.
 */
export function landingPath(
	returnTo: string | null | undefined,
	notice: { connected: string } | { error: string; provider: string }
): string {
	const safe =
		typeof returnTo === 'string' &&
		returnTo.startsWith('/') &&
		!returnTo.startsWith('//') &&
		!returnTo.includes('\\') &&
		!/[\u0000-\u001f]/.test(returnTo)
			? returnTo
			: '/sources';
	const url = new URL(safe, 'http://site.invalid');
	if ('connected' in notice) {
		url.searchParams.set('connected', notice.connected);
	} else {
		url.searchParams.set('connect_error', notice.error);
		url.searchParams.set('provider', notice.provider);
	}
	return `${url.pathname}${url.search}${url.hash}`;
}
