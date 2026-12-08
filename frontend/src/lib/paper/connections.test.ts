import { describe, expect, it } from 'vitest';
import {
	cardState,
	connectedSourceName,
	connectErrorMessage,
	landingPath,
	noticeFromQuery
} from './connections';
import type { Connection, ProviderStatus } from './types';

const configured: ProviderStatus[] = [{ provider: 'spotify', configured: true, can_manage: false }];
const account = (over: Partial<Connection> = {}): Connection => ({
	id: '11111111-1111-4111-8111-111111111111',
	provider: 'spotify',
	display_name: 'Ada',
	status: 'connected',
	scopes: ['user-follow-read'],
	connected_at: '2026-11-10T12:00:00Z',
	...over
});

describe('which card the Spotify tile shows', () => {
	it('points at Sources on a page that did not load connections', () => {
		expect(cardState('spotify', undefined, undefined)).toEqual({ kind: 'elsewhere' });
		expect(cardState('spotify', configured, undefined)).toEqual({ kind: 'elsewhere' });
	});

	it('says it is not set up when the instance has no Spotify app', () => {
		expect(cardState('spotify', [{ provider: 'spotify', configured: false, can_manage: false }], [])).toEqual({
			kind: 'not_set_up'
		});
		expect(cardState('spotify', [], [])).toEqual({ kind: 'not_set_up' });
	});

	it('offers Connect when nothing is connected', () => {
		expect(cardState('spotify', configured, [])).toEqual({ kind: 'connect' });
	});

	it('lists the connected accounts, whatever their status', () => {
		const ok = account();
		const stale = account({ id: '22222222-2222-4222-8222-222222222222', status: 'needs_reconnect' });
		expect(cardState('spotify', configured, [ok, stale])).toEqual({
			kind: 'accounts',
			accounts: [ok, stale]
		});
	});

	it('ignores connections to another provider', () => {
		expect(cardState('spotify', configured, [account({ provider: 'lastfm' })])).toEqual({
			kind: 'connect'
		});
	});

	it('says not set up even when accounts are stored, if the instance turned the provider off', () => {
		expect(cardState('spotify', [], [account()])).toEqual({ kind: 'not_set_up' });
	});
});

describe('a source made from a connected account', () => {
	it('is named after the account', () => {
		expect(connectedSourceName('Spotify', 'Ada')).toBe('Spotify · Ada');
	});

	it('fits the 100 characters the API takes', () => {
		expect(connectedSourceName('Spotify', 'x'.repeat(300))).toHaveLength(100);
	});
});

describe('the sentence for a sign-in that did not connect', () => {
	it.each([
		['invalid_state', /expired or was already used/],
		['connection_refused', /cancelled or Spotify refused it/],
		['provider_unavailable', /could not be reached/],
		['provider_not_configured', /not set up on this instance/],
		['needs_reconnect', /needs to be connected again/],
		['not_found', /was not found/]
	])('%s', (code, pattern) => {
		expect(connectErrorMessage(code)).toMatch(pattern);
	});

	it('has a safe default for a code it does not know', () => {
		expect(connectErrorMessage('who_knows')).toBe('Spotify did not connect. Try again.');
		expect(connectErrorMessage(undefined)).toBe('Spotify did not connect. Try again.');
	});
});

describe('the notice after the callback', () => {
	const q = (query: string) => new URLSearchParams(query);

	it('says which account is connected', () => {
		expect(noticeFromQuery(q('connected=spotify'))).toEqual({
			kind: 'connected',
			message: 'Spotify is connected.'
		});
	});

	it('explains a refusal', () => {
		const notice = noticeFromQuery(q('connect_error=invalid_state&provider=spotify'));
		expect(notice?.kind).toBe('error');
		expect(notice?.message).toMatch(/expired or was already used/);
	});

	it('shows nothing for no query', () => {
		expect(noticeFromQuery(q(''))).toBeNull();
		expect(noticeFromQuery(q('settings=abc'))).toBeNull();
	});

	it('never puts text from the address on the page', () => {
		expect(noticeFromQuery(q('connected=<script>alert(1)</script>'))).toBeNull();
		const notice = noticeFromQuery(q('connect_error=<b>x</b>&provider=<i>y</i>'));
		expect(notice?.message).toBe('Spotify did not connect. Try again.');
		expect(notice?.message).not.toContain('<');
	});
});

describe('where the callback lands', () => {
	it('returns to the path the API named, with the notice added', () => {
		expect(landingPath('/sources', { connected: 'spotify' })).toBe('/sources?connected=spotify');
		expect(landingPath('/sources?x=1#top', { connected: 'spotify' })).toBe(
			'/sources?x=1&connected=spotify#top'
		);
	});

	it('falls back to /sources for anything that is not a path on this site', () => {
		for (const bad of [
			'https://evil.example/',
			'//evil.example/',
			'/\\evil.example',
			'javascript:alert(1)',
			'sources',
			'',
			null,
			undefined,
			'/a\nb'
		]) {
			expect(landingPath(bad, { connected: 'spotify' })).toBe('/sources?connected=spotify');
		}
	});

	it('carries a failure and its provider', () => {
		expect(landingPath(null, { error: 'invalid_state', provider: 'spotify' })).toBe(
			'/sources?connect_error=invalid_state&provider=spotify'
		);
	});
});
