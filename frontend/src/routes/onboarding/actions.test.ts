import { beforeEach, expect, it, vi } from 'vitest';
import { actions } from './+page.server';

const api = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({
	apiFetch: api,
	messageFor: () => 'Try again.'
}));

function event(fields: [string, string][] = []) {
	const body = new FormData();
	for (const [name, value] of fields) body.append(name, value);
	const url = new URL('http://127.0.0.1/onboarding');
	return { url, request: new Request(url, { method: 'POST', body }) } as never;
}

beforeEach(() => api.mockReset());

it('builds the first edition from the linked sources, sending no selection protocol', async () => {
	api.mockResolvedValue({ ok: true, data: { profile_id: 'paper', job_id: 42 } });
	await expect(actions.createPaper(event([
		['selection_present', '1'], ['shown_source', 'a'], ['selected_source', 'a']
	]))).rejects.toMatchObject({ status: 303 });
	expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/onboarding', {
		method: 'POST', body: {}
	});
});

it('reports a typed refusal for the first edition', async () => {
	api.mockResolvedValue({ ok: false, status: 422, code: 'onboarding_sources_required' });
	const result = await actions.createPaper(event([]));
	expect(result).toMatchObject({
		status: 422,
		data: { action: 'createPaper', message: 'Try again.' }
	});
});

it('maps a backend outage to a gateway failure', async () => {
	api.mockResolvedValue({ ok: false, status: 503 });
	const result = await actions.createPaper(event([]));
	expect(result).toMatchObject({ status: 502, data: { action: 'createPaper' } });
});
