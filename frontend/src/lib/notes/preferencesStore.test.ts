import { describe, expect, it, vi } from 'vitest';
import { NotebookPreferences } from './preferencesStore.svelte';
import { accountAppearance, defaultView, toPayload, type PreferenceRecord } from './preferences';

const initial: PreferenceRecord = { userId: 'own-user', saved: false, appearance: accountAppearance(defaultView()) };
const answer = (appearance = initial.appearance, saved = true, userId = initial.userId, etag: string | null = '"etag-a"') => new Response(JSON.stringify({ user_id: userId, saved, preferences: toPayload(appearance) }), { headers: etag === null ? {} : { etag } });

function deferred<T>() {
	let resolve!: (value: T) => void;
	const promise = new Promise<T>((done) => { resolve = done; });
	return { promise, resolve };
}

describe('account appearance persistence', () => {
	it('never saves defaults or edits when the account load failed', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(answer(initial.appearance, false));
		const prefs = new NotebookPreferences(null, fetcher);
		expect(prefs.status).toBe('load-error');
		await prefs.edit({ theme: 'night' });
		expect(fetcher).not.toHaveBeenCalled();
		await prefs.retry();
		expect(fetcher).toHaveBeenCalledExactlyOnceWith('/api/notebook/prefs', { method: 'GET' });
		expect(prefs.status).toBe('ready');
		expect(prefs.appearance.theme).toBe('light');
	});

	it('does not auto-save a successful load, even when the account has no saved row', () => {
		const fetcher = vi.fn<typeof fetch>();
		const prefs = new NotebookPreferences(initial, fetcher);
		expect(prefs.ready).toBe(true);
		expect(prefs.hasSaved).toBe(false);
		expect(fetcher).not.toHaveBeenCalled();
	});

	it('updates controls optimistically and sends only appearance fields', async () => {
		const request = deferred<Response>();
		const fetcher = vi.fn<typeof fetch>().mockReturnValue(request.promise);
		const prefs = new NotebookPreferences(initial, fetcher);
		const save = prefs.edit({ theme: 'night' });
		expect(prefs.appearance.theme).toBe('night');
		expect(prefs.status).toBe('saving');
		expect(fetcher.mock.calls[0][0]).toBe('/api/notebook/prefs');
		expect(fetcher.mock.calls[0][1]?.method).toBe('PUT');
		expect(fetcher.mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'if-none-match': '*' }));
		expect(JSON.parse(fetcher.mock.calls[0][1]?.body as string)).toEqual({ ...toPayload(initial.appearance), theme: 'night' });
		request.resolve(answer({ ...initial.appearance, theme: 'night' }));
		await save;
		expect(prefs.hasSaved).toBe(true);
		expect(prefs.status).toBe('saved');
	});

	it('serializes and coalesces newer edits without adopting an old acknowledgement', async () => {
		const first = deferred<Response>();
		const second = deferred<Response>();
		const fetcher = vi.fn<typeof fetch>().mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
		const prefs = new NotebookPreferences(initial, fetcher);
		const saved = prefs.edit({ theme: 'sepia' });
		void prefs.edit({ font: 'mono' });
		void prefs.edit({ size: 23 });
		expect(fetcher).toHaveBeenCalledTimes(1);
		first.resolve(answer({ ...initial.appearance, theme: 'sepia' }));
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(2));
		expect(prefs.appearance).toMatchObject({ theme: 'sepia', font: 'mono', size: 23 });
		expect(prefs.status).toBe('saving');
		second.resolve(answer(prefs.appearance));
		await saved;
		expect(prefs.status).toBe('saved');
		expect(fetcher.mock.calls[1][1]?.headers).toEqual(expect.objectContaining({ 'if-match': '"etag-a"' }));
		expect(JSON.parse(fetcher.mock.calls[1][1]?.body as string)).toMatchObject({ theme: 'sepia', font: 'mono', size: 23 });
	});

	it('retains the latest unsaved choice for explicit retry after failure', async () => {
		const first = deferred<Response>();
		const fetcher = vi.fn<typeof fetch>().mockReturnValueOnce(first.promise).mockImplementationOnce(async () => answer(prefs.appearance));
		const prefs = new NotebookPreferences(initial, fetcher);
		const failed = prefs.edit({ theme: 'night' });
		void prefs.edit({ accent: 'plum' });
		first.resolve(new Response(null, { status: 503 }));
		await failed;
		expect(prefs.status).toBe('save-error');
		expect(prefs.appearance).toMatchObject({ theme: 'night', accent: 'plum' });
		expect(prefs.hasSaved).toBe(false);
		await prefs.retry();
		expect(prefs.status).toBe('saved');
		expect(JSON.parse(fetcher.mock.calls[1][1]?.body as string)).toMatchObject({ theme: 'night', accent: 'plum' });
	});

	it('rejects malformed and wrong-account acknowledgements', async () => {
		for (const response of [new Response('{}'), answer(initial.appearance, true, 'other-user'), answer(initial.appearance, false)]) {
			const prefs = new NotebookPreferences(initial, vi.fn<typeof fetch>().mockResolvedValue(response));
			await prefs.edit({ theme: 'night' });
			expect(prefs.status).toBe('save-error');
			expect(prefs.appearance.theme).toBe('night');
		}
	});

	it('imports only on explicit request and keeps an existing server record from another device', async () => {
		const server = { ...initial.appearance, theme: 'sepia' as const, accent: 'sage' as const };
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(answer(server));
		const prefs = new NotebookPreferences(initial, fetcher);
		expect(fetcher).not.toHaveBeenCalled();
		await prefs.importLegacy({ ...initial.appearance, theme: 'night' });
		expect(fetcher.mock.calls[0][0]).toBe('/api/notebook/prefs');
		expect(fetcher.mock.calls[0][1]?.headers).toEqual(expect.objectContaining({ 'if-none-match': '*' }));
		expect(prefs.appearance).toEqual(server);
		expect(prefs.hasSaved).toBe(true);
		await prefs.importLegacy(initial.appearance);
		expect(fetcher).toHaveBeenCalledTimes(1);
	});

	it('retries a failed import conditionally, never as an unconditional overwrite', async () => {
		const fetcher = vi.fn<typeof fetch>().mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce(answer());
		const prefs = new NotebookPreferences(initial, fetcher);
		await prefs.importLegacy({ ...initial.appearance, theme: 'night' });
		expect(prefs.status).toBe('save-error');
		await prefs.retry();
		expect(fetcher.mock.calls.map(([url]) => url)).toEqual(['/api/notebook/prefs', '/api/notebook/prefs']);
		expect(fetcher.mock.calls.every(([, init]) => new Headers(init?.headers).get('if-none-match') === '*')).toBe(true);
	});

	it('rejects a successful write without a strong ETag', async () => {
		const prefs = new NotebookPreferences(initial, vi.fn<typeof fetch>().mockResolvedValue(answer(initial.appearance, true, initial.userId, null)));
		await prefs.edit({ theme: 'night' });
		expect(prefs.status).toBe('save-error');
	});

	it('does not disguise an invalid load response as an empty account', async () => {
		const prefs = new NotebookPreferences(null, vi.fn<typeof fetch>().mockResolvedValue(new Response('{}')));
		await prefs.retry();
		expect(prefs.status).toBe('load-error');
		expect(prefs.userId).toBeNull();
		expect(prefs.ready).toBe(false);
	});
});
