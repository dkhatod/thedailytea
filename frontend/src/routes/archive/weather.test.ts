import { describe, expect, it, vi } from 'vitest';
import { fetchDailyHistory } from '../../lib/weather/provider';

const place = { version: 1 as const, label: 'Test place', latitude: 37.23, longitude: -80.4 };
const response = (date: string) => new Response(JSON.stringify({ daily: { time: [date], weather_code: [61], temperature_2m_max: [11] } }), { status: 200 });

describe('historical weather', () => {
	it('uses one forecast range for a recent month and preserves daily values', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response('2026-11-01'));
		const result = await fetchDailyHistory(place, '2026-11', new AbortController().signal, fetcher, new Date('2026-12-01T12:00:00Z'));
		expect(result).toEqual([{ date: '2026-11-01', code: 61, maxCelsius: 11 }]);
		const url = new URL(String(fetcher.mock.calls[0][0]));
		expect(url.hostname).toBe('api.open-meteo.com');
		expect(url.searchParams.get('start_date')).toBe('2026-11-01');
		expect(url.searchParams.get('end_date')).toBe('2026-11-30');
	});
	it('uses the historical endpoint for old months', async () => {
		const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response('2026-01-01'));
		await fetchDailyHistory(place, '2026-01', new AbortController().signal, fetcher, new Date('2026-12-01T12:00:00Z'));
		expect(new URL(String(fetcher.mock.calls[0][0])).hostname).toBe('archive-api.open-meteo.com');
	});
	it('splits a month crossing the forecast boundary without overlap', async () => {
		const fetcher = vi.fn<typeof fetch>().mockImplementation(async (input) => response(new URL(String(input)).searchParams.get('start_date')!));
		await fetchDailyHistory(place, '2026-09', new AbortController().signal, fetcher, new Date('2026-12-15T12:00:00Z'));
		const urls = fetcher.mock.calls.map(([input]) => new URL(String(input)));
		expect(urls.map((url) => [url.hostname, url.searchParams.get('start_date'), url.searchParams.get('end_date')])).toEqual([
			['archive-api.open-meteo.com', '2026-09-01', '2026-09-14'],
			['api.open-meteo.com', '2026-09-15', '2026-09-30']
		]);
	});
});
