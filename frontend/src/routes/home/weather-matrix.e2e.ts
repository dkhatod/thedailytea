import { expect, test } from '@playwright/test';
import { backdropCases, mockWeatherPrefs, PARIS } from './homepage-support';

for (const weather of backdropCases) {
	for (const time of ['day', 'night'] as const) {
		for (const width of [375, 768, 1280]) {
			test(`${weather.theme} / ${time} / ${width}px`, async ({ page, context, request, baseURL }, testInfo) => {
				await page.setViewportSize({ width, height: 900 });
				await page.emulateMedia({ reducedMotion: 'reduce' });
				const session = `weather-matrix-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
				const response = await request.put(`http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`, {
					headers: { cookie: `tdt_session=${session}`, 'x-appearance-token': `appearance-${session}` },
					data: { time_preference: 'auto' }
				});
				expect(response.ok()).toBe(true);
				await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
				await mockWeatherPrefs(page, { location: PARIS, unit: 'F', mode: 'manual' });
				await page.route('https://api.open-meteo.com/**', route => {
					const now = Math.floor(Date.now() / 1000);
					const dayStart = Math.floor(now / 86400) * 86400;
					const days = [0, 1, 2];
					return route.fulfill({ json: {
						current: { time: now, temperature_2m: weather.temperature, weather_code: weather.code, wind_speed_10m: weather.wind, is_day: time === 'day' ? 1 : 0 },
						daily: {
							time: days.map(day => dayStart + day * 86400),
							sunrise: days.map(day => now + (time === 'day' ? -21600 : 21600) + day * 86400),
							sunset: days.map(day => now + (time === 'day' ? 21600 : -21600) + day * 86400)
						}
					} });
				});
				const errors: string[] = [];
				page.on('pageerror', error => errors.push(error.message));
				await page.goto('/home');
				await expect(page.locator('.app-content')).toHaveAttribute('data-weather', weather.theme);
				await expect(page.locator('body')).toHaveAttribute('data-time', time);
				await expect(page.locator('.newsstand')).toHaveAttribute('data-weather', weather.theme);
				const backdrop = page.locator('.backdrop');
				await expect(backdrop).toHaveAttribute('data-weather', weather.theme);
				await expect(backdrop.locator('.cloud')).toHaveCount(weather.clouds);
				await expect(backdrop.locator('.particle')).toHaveCount(weather.particles);
				await expect(backdrop.locator('.fogband')).toHaveCount(weather.fog);
				await expect(backdrop.locator('.leaf')).toHaveCount(weather.leaves);
				await expect(backdrop.locator('.ground-snow')).toHaveCount(weather.snow);
				await expect(page.locator('.greeting')).toBeVisible();
				await expect(page.locator('summary.wxchip')).toContainText('°F');
				await expect(page.getByRole('button', { name: 'List', exact: true })).toBeVisible();
				if (time === 'night') {
					await expect(backdrop.locator('.night-sky')).toBeVisible();
					await expect(page.locator('.newsstand .night-greeting')).toBeVisible();
				} else {
					await expect(backdrop.locator('.night-sky')).toBeHidden();
					await expect(page.locator('.newsstand .night-greeting')).toBeHidden();
				}
				expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
				expect(errors).toEqual([]);
				await page.evaluate(() => document.fonts.ready);
				await testInfo.attach('viewport', { body: await page.screenshot(), contentType: 'image/png' });
			});
		}
	}
}
