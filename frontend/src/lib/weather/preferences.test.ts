import { describe, expect, it, vi } from 'vitest';
import { loadPreferences, preferenceWriter } from './preferences';

const place = { version: 1 as const, label: 'Paris', latitude: 48.86, longitude: 2.35 };

describe('account weather preferences', () => {
	it('loads validated account preferences without using browser storage', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ saved: true, preferences: { location: place, unit: 'C' } })));
		await expect(loadPreferences(fetcher)).resolves.toEqual({ location: place, unit: 'C', mode: 'manual' });
		expect(fetcher).toHaveBeenCalledWith('/api/weather/prefs', { cache: 'no-store' });
	});
	it('loads device mode and rejects unknown modes', async () => {
		const response = (mode: string) => vi.fn<typeof fetch>().mockResolvedValue(new Response(JSON.stringify({ saved: true, preferences: { location: place, unit: 'F', mode } })));
		await expect(loadPreferences(response('device'))).resolves.toEqual({ location: place, unit: 'F', mode: 'device' });
		await expect(loadPreferences(response('other'))).rejects.toThrow();
	});
	it('rejects failed and malformed loads', async () => {
		for (const response of [new Response('', { status: 503 }), new Response(JSON.stringify({ saved: true, preferences: { unit: 'F' } }))]) {
			await expect(loadPreferences(vi.fn<typeof fetch>().mockResolvedValue(response))).rejects.toThrow();
		}
	});
	it('serializes full snapshots and reports only the latest result', async () => {
		let finish!: (response: Response) => void;
		const fetcher = vi.fn<typeof fetch>().mockImplementationOnce(() => new Promise(resolve => { finish = resolve; })).mockResolvedValue(new Response('{}'));
		const report = vi.fn();
		const save = preferenceWriter(report, fetcher);
		save({ location: place, unit: 'C', mode: 'device' });
		save({ location: null, unit: 'C', mode: 'manual' });
		await vi.waitFor(() => expect(fetcher).toHaveBeenCalledTimes(1));
		finish(new Response('', { status: 503 }));
		await vi.waitFor(() => expect(report).toHaveBeenCalledWith(true));
		expect(fetcher).toHaveBeenCalledTimes(2);
		expect(JSON.parse(String(fetcher.mock.calls[1][1]?.body))).toEqual({ location: null, unit: 'C', mode: 'manual' });
		expect(report).toHaveBeenCalledTimes(1);
	});
	it('reports a failed save', async () => {
		const report = vi.fn();
		preferenceWriter(report, vi.fn<typeof fetch>().mockRejectedValue(new Error('offline')))({ location: null, unit: 'F', mode: 'manual' });
		await vi.waitFor(() => expect(report).toHaveBeenCalledWith(false));
	});
});
