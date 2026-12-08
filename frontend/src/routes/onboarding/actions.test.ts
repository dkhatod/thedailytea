import { beforeEach, expect, it, vi } from 'vitest';
import { actions } from './+page.server';

const api = vi.hoisted(() => vi.fn());
vi.mock('../../lib/server/api', () => ({
	apiFetch: api,
	messageFor: () => 'Try again.'
}));

function event(fields: [string, string][]) {
	const body = new FormData();
	for (const [name, value] of fields) body.append(name, value);
	const url = new URL('http://127.0.0.1/onboarding');
	return { url, request: new Request(url, { method: 'POST', body }) } as never;
}

beforeEach(() => api.mockReset());

it('sends the displayed and checked sources when building the paper', async () => {
	api.mockResolvedValue({ ok: true, data: { profile_id: 'paper', job_id: 42 } });
	await expect(actions.createPaper(event([
		['selection_present', '1'], ['shown_source', 'a'], ['shown_source', 'b'], ['selected_source', 'a']
	]))).rejects.toMatchObject({ status: 303 });
	expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/onboarding', {
		method: 'POST', body: { skip_setup: true, selection: { shown: ['a', 'b'], selected: ['a'] } }
	});
});

it('keeps retry requests without a selection compatible', async () => {
	api.mockResolvedValue({ ok: true, data: { profile_id: 'paper', job_id: 42 } });
	await expect(actions.createPaper(event([]))).rejects.toMatchObject({ status: 303 });
	expect(api).toHaveBeenCalledWith(expect.anything(), '/v1/onboarding', {
		method: 'POST', body: { skip_setup: true }
	});
});

it('keeps unchecked choices when creating the paper fails', async () => {
	api.mockResolvedValue({ ok: false, status: 503 });
	const result = await actions.createPaper(event([
		['selection_present', '1'], ['shown_source', 'a'], ['shown_source', 'b'], ['selected_source', 'a']
	]));
	expect(result).toMatchObject({ status: 502, data: { selectedSources: ['a'] } });
});
