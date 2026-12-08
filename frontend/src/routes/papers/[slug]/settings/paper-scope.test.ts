import { expect, it, vi } from 'vitest';
import { load } from './+page.server';

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock('../../../../lib/server/api', () => ({ apiFetch: fetchMock, messageFor: () => 'error' }));

it('names and loads the paper in the route, not the default paper', async () => {
	fetchMock.mockImplementation(async (_event: unknown, path: string) => {
		if (path === '/v1/profiles/paper-b') return { ok: true, data: { id: 'paper-b', name: 'Second' } };
		if (path === '/v1/profiles/default') return { ok: true, data: { id: 'paper-a', name: 'First' } };
		if (path.endsWith('/schedule')) return { ok: true, data: { days: [], time: '07:00', timezone: 'UTC' } };
		if (path.includes('/library/sources')) return { ok: true, data: { items: [], summary: {}, next_name: null, next_id: null } };
		if (path.endsWith('/desks')) return { ok: true, data: { desks: [] } };
		return { ok: true, data: [] };
	});
	const event = { params: { slug: 'paper-b' }, cookies: { get: () => 'session' }, url: new URL('http://localhost/papers/paper-b/settings') };
	const result = await load(event as never);
	expect(result).toMatchObject({ paperName: 'Second' });
});
