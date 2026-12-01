import { beforeEach, describe, expect, it, vi } from 'vitest';
import { connectionActions } from './connectionActions';

const fetchMock = vi.hoisted(() => vi.fn());

vi.mock('./api', () => ({
	apiFetch: fetchMock,
	messageFor: (code: string) => `message:${code}`
}));

const ID = '11111111-1111-4111-8111-111111111111';

function event(fields: Record<string, string>) {
	const body = new FormData();
	for (const [key, value] of Object.entries(fields)) body.set(key, value);
	return {
		url: new URL('http://localhost/sources'),
		request: new Request('http://localhost/sources', { method: 'POST', body }),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as unknown as Parameters<typeof connectionActions.connectProvider>[0];
}

beforeEach(() => fetchMock.mockReset());

describe('connect', () => {
	it('starts the sign-in and sends the browser to the provider’s page', async () => {
		fetchMock.mockResolvedValue({
			ok: true,
			data: { authorize_url: 'https://accounts.spotify.com/authorize?x=1' }
		});
		await expect(connectionActions.connectProvider(event({ provider: 'spotify' }))).rejects.toMatchObject({
			status: 303,
			location: 'https://accounts.spotify.com/authorize?x=1'
		});
		expect(fetchMock).toHaveBeenCalledWith(expect.anything(), '/v1/connections/spotify/start', {
			method: 'POST',
			body: { return_to: '/sources' }
		});
	});

	it('follows only the provider’s own sign-in origin, whatever address comes back', async () => {
		for (const url of [
			'https://evil.example/authorize',
			'http://accounts.spotify.com/authorize',
			'https://accounts.spotify.com.evil.example/authorize',
			'/sources',
			'not a url'
		]) {
			fetchMock.mockResolvedValue({ ok: true, data: { authorize_url: url } });
			const result = await connectionActions.connectProvider(event({ provider: 'spotify' }));
			expect(result).toMatchObject({ status: 502 });
		}
	});

	it('brings the browser back to the page that started the sign-in, if it is on this site', async () => {
		fetchMock.mockResolvedValue({
			ok: true,
			data: { authorize_url: 'https://accounts.spotify.com/authorize?x=1' }
		});
		await expect(
			connectionActions.connectProvider(
				event({ provider: 'spotify', return_to: '/onboarding?step=sources' })
			)
		).rejects.toMatchObject({ status: 303 });
		expect(fetchMock.mock.calls[0][2].body).toEqual({ return_to: '/onboarding?step=sources' });

		fetchMock.mockClear();
		await expect(
			connectionActions.connectProvider(event({ provider: 'spotify', return_to: '//evil.example' }))
		).rejects.toMatchObject({ status: 303 });
		expect(fetchMock.mock.calls[0][2].body).toEqual({ return_to: '/sources' });
	});

	it('refuses a provider name that is not a plain word, without calling the API', async () => {
		for (const bad of ['', '../x', 'spotify/start?', 'Spotify', 'a b']) {
			const result = await connectionActions.connectProvider(event({ provider: bad }));
			expect(result).toMatchObject({ status: 400 });
		}
		expect(fetchMock).not.toHaveBeenCalled();
	});

	it('says Connect is not set up when the API says so', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'provider_not_configured' });
		const result = await connectionActions.connectProvider(event({ provider: 'spotify' }));
		expect(result).toMatchObject({
			status: 404,
			data: { action: 'connectProvider', message: 'message:provider_not_configured' }
		});
	});

	it('sends a signed-out user to sign in', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 401, code: 'authentication_required' });
		await expect(connectionActions.connectProvider(event({ provider: 'spotify' }))).rejects.toMatchObject({
			status: 303,
			location: '/login'
		});
	});
});

describe('disconnect', () => {
	it('posts the connection id and says it is done', async () => {
		fetchMock.mockResolvedValue({ ok: true, data: {} });
		const result = await connectionActions.disconnectProvider(event({ connection_id: ID }));
		expect(result).toEqual({ action: 'disconnectProvider', disconnected: true });
		expect(fetchMock).toHaveBeenCalledWith(expect.anything(), `/v1/connections/${ID}/disconnect`, {
			method: 'POST'
		});
	});

	it('refuses an id that is not a uuid, so nothing odd reaches the API path', async () => {
		for (const bad of ['', '../me', `${ID}/x`, 'abc']) {
			const result = await connectionActions.disconnectProvider(event({ connection_id: bad }));
			expect(result).toMatchObject({ status: 400 });
		}
		expect(fetchMock).not.toHaveBeenCalled();
	});

	it('does not claim success when the connection is not the user’s', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'not_found' });
		const result = await connectionActions.disconnectProvider(event({ connection_id: ID }));
		expect(result).toMatchObject({ status: 404, data: { message: 'message:not_found' } });
	});
});

describe('add the source a connected account makes', () => {
	it('names it after the account and does not wait for a first fetch', async () => {
		fetchMock.mockResolvedValue({ ok: true, data: { name: 'Spotify · Ada', already_following: false } });
		const result = await connectionActions.addConnected(
			event({ provider: 'spotify', connection_id: ID, display_name: 'Ada' })
		);
		expect(result).toEqual({ action: 'addSource', added: 'Spotify · Ada', already: false });
		expect(fetchMock).toHaveBeenCalledWith(expect.anything(), '/v1/sources/plugin', {
			method: 'POST',
			body: {
				plugin_id: 'spotify',
				config: { connection_id: ID },
				name: 'Spotify · Ada',
				verify: false
			}
		});
	});

	it('reports a source that was already there', async () => {
		fetchMock.mockResolvedValue({ ok: true, data: { name: 'Spotify · Ada', already_following: true } });
		const result = await connectionActions.addConnected(
			event({ provider: 'spotify', connection_id: ID, display_name: 'Ada' })
		);
		expect(result).toMatchObject({ already: true });
	});

	it('refuses an unknown provider or a bad id without calling the API', async () => {
		for (const fields of [
			{ provider: 'myspace', connection_id: ID },
			{ provider: 'spotify', connection_id: 'nope' },
			{ provider: 'spotify', connection_id: '' }
		]) {
			expect(await connectionActions.addConnected(event(fields))).toMatchObject({ status: 400 });
		}
		expect(fetchMock).not.toHaveBeenCalled();
	});

	it('passes the API’s refusal on, such as another user’s connection being a 404', async () => {
		fetchMock.mockResolvedValue({ ok: false, status: 404, code: 'not_found' });
		const result = await connectionActions.addConnected(
			event({ provider: 'spotify', connection_id: ID, display_name: 'Ada' })
		);
		expect(result).toMatchObject({ status: 404, data: { message: 'message:not_found' } });
	});
});
