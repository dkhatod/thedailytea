import { beforeEach, describe, expect, it, vi } from 'vitest';
import { sourceActions } from './sourceActions';

const fetchMock = vi.hoisted(() => vi.fn());

vi.mock('./api', () => ({
	apiFetch: fetchMock,
	messageFor: (code: string) => `message:${code}`
}));

function event(fields: Record<string, string>) {
	const body = new FormData();
	for (const [key, value] of Object.entries(fields)) body.set(key, value);
	return {
		url: new URL('http://localhost/onboarding?step=sources'),
		request: new Request('http://localhost/onboarding?step=sources', { method: 'POST', body }),
		cookies: { get: () => 'session' },
		fetch: async () => new Response('{}')
	} as never;
}

beforeEach(() => {
	fetchMock.mockReset();
	// The starter catalog, read first by addSource.
	fetchMock.mockResolvedValue({ ok: true, data: [] });
});

describe('a pasted plugin link', () => {
	it('opens its setup card on the page it was pasted on', async () => {
		await expect(
			sourceActions.addSource(
				event({ source: 'https://www.youtube.com/@someone', return_to: '/onboarding?step=sources' })
			)
		).rejects.toMatchObject({
			status: 303,
			location:
				'/onboarding?step=sources&setup=youtube&link=https%3A%2F%2Fwww.youtube.com%2F%40someone'
		});
	});

	it('still opens it on Sources when no page is named, or the named one is not on this site', async () => {
		for (const back of [undefined, 'https://evil.example/', '//evil.example']) {
			const fields: Record<string, string> = { source: 'https://www.youtube.com/@someone' };
			if (back) fields.return_to = back;
			await expect(sourceActions.addSource(event(fields))).rejects.toMatchObject({
				location: '/sources?setup=youtube&link=https%3A%2F%2Fwww.youtube.com%2F%40someone'
			});
		}
	});
});

describe('a source created from a setup card', () => {
	const plugin = {
		id: 'anilist',
		name: 'AniList',
		version: '1',
		config_schema: {
			type: 'object',
			properties: { username: { type: 'string', readOnly: true } },
			required: ['username']
		}
	};

	it('goes back to the page that opened the card', async () => {
		fetchMock
			.mockResolvedValueOnce({ ok: true, data: [plugin] })
			.mockResolvedValueOnce({ ok: true, data: { name: 'AniList · ada' } });
		await expect(
			sourceActions.setupSource(
				event({ plugin_id: 'anilist', identity: 'ada', return_to: '/onboarding?step=sources' })
			)
		).rejects.toMatchObject({ status: 303, location: '/onboarding?step=sources' });
	});

	it('goes back to Sources by default', async () => {
		fetchMock
			.mockResolvedValueOnce({ ok: true, data: [plugin] })
			.mockResolvedValueOnce({ ok: true, data: { name: 'AniList · ada' } });
		await expect(
			sourceActions.setupSource(event({ plugin_id: 'anilist', identity: 'ada' }))
		).rejects.toMatchObject({ status: 303, location: '/sources' });
	});
});
