import { beforeEach, expect, it, vi } from 'vitest';
import { POST } from './+server';

const fetchMock = vi.hoisted(() => vi.fn());
vi.mock('../../../../../lib/server/api', () => ({ apiFetch: fetchMock }));

beforeEach(() => fetchMock.mockReset());

it('explains the page limit without exposing backend details', async () => {
	fetchMock.mockResolvedValue({ ok: false, status: 422, code: 'edition_page_limit' });
	const event = {
		cookies: { get: () => 'session' },
		params: { slug: 'paper-1' },
		request: new Request('http://localhost/preview', {
			method: 'POST', body: JSON.stringify({ layout: {} })
		})
	} as unknown as Parameters<typeof POST>[0];
	const response = await POST(event);
	expect(response.status).toBe(422);
	expect(await response.json()).toMatchObject({
		code: 'edition_page_limit',
		message: expect.stringContaining('Reduce the number of stories')
	});
});
