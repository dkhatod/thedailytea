import { expect, test } from '@playwright/test';

for (const preference of ['day', 'night'] as const) {
	test(`restores the ${preference} preference on a non-profile page`, async ({ page }) => {
		await page.addInitScript((value) => localStorage.setItem('dailytea-appearance-last-v1', JSON.stringify({ version: 1, value })), preference);
		await page.goto('/login');
		await expect(page.locator('body')).toHaveAttribute('data-time', preference);
		await page.reload();
		await expect(page.locator('body')).toHaveAttribute('data-time', preference);
	});
}

test('shared body follows solar transitions and visibility independently of weather', async ({ page, context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
	await page.route('**/api/weather/prefs', route => route.fulfill({ json: { user_id: 'test-user', write_token: 'weather-test-token', saved: true, preferences: { location: { version: 1, label: 'Paris', latitude: 48.86, longitude: 2.35 }, unit: 'F', mode: 'manual' } } }));
	const now = Math.floor(Date.now() / 1000);
	const day = Math.floor(now / 86400) * 86400;
	await page.route('https://api.open-meteo.com/**', route => route.fulfill({ json: {
		current: { time: now, temperature_2m: 20, weather_code: 61, wind_speed_10m: 10, is_day: 0 },
		daily: { time: [day, day + 86400, day + 172800], sunrise: [now + 3, now + 86400, now + 172800], sunset: [now + 30, now + 86500, now + 172900] }
	} }));
	await page.goto('/archive');
	await expect(page.locator('.app-content')).toHaveAttribute('data-weather', 'rain');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'day', { timeout: 7000 });
	await page.evaluate((future) => {
		Date.now = () => future;
		document.dispatchEvent(new Event('visibilitychange'));
	}, (now + 31) * 1000);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await expect(page.locator('.app-content')).toHaveAttribute('data-weather', 'rain');
});

test('restores solar time on a non-weather page and reuses it across page loads', async ({ page, context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
	await page.route('**/api/weather/prefs', route => route.fulfill({ json: { user_id: 'test-user', write_token: 'weather-test-token', saved: true, preferences: { location: { version: 1, label: 'Paris', latitude: 48.86, longitude: 2.35 }, unit: 'F', mode: 'manual' } } }));
	let requests = 0;
	const now = Math.floor(Date.now() / 1000);
	const day = Math.floor(now / 86400) * 86400;
	await page.route('https://api.open-meteo.com/**', route => {
		requests++;
		return route.fulfill({ json: { current: { time: now, temperature_2m: 20, weather_code: 61, wind_speed_10m: 10, is_day: 0 }, daily: { time: [day, day + 86400, day + 172800], sunrise: [now + 3600, now + 86400, now + 172800], sunset: [now + 7200, now + 90000, now + 176400] } } });
	});
	await page.goto('/notes');
	await expect.poll(() => requests).toBe(1);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await page.goto('/archive');
	await expect(page.locator('.app-content')).toHaveAttribute('data-weather', 'rain');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await page.reload();
	await expect(page.locator('.app-content')).toHaveAttribute('data-weather', 'rain');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	expect(requests).toBe(1);
});
