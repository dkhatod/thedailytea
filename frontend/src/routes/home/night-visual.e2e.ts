import { expect, test } from '@playwright/test';
import { backdropCases, delivery, mockWeather, mockWeatherPrefs, PARIS } from './homepage-support';
import { nightCopy } from './night-copy';
import type { WeatherTheme } from '../../lib/weather/weather';

test.beforeEach(async ({ context, request, baseURL }, testInfo) => {
	const session = `night-visual-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const response = await request.put(`http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`, {
		headers: { cookie: `tdt_session=${session}`, 'x-appearance-token': `appearance-${session}` },
		data: { time_preference: 'night' }
	});
	expect(response.ok()).toBe(true);
	await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
});

for (const weather of backdropCases) {
	test(`${weather.theme} night keeps an opaque sky and weather-specific delivery`, async ({ page }) => {
		await page.emulateMedia({ reducedMotion: 'no-preference' });
		await mockWeatherPrefs(page, { location: PARIS, unit: 'F' });
		await page.route('https://api.open-meteo.com/**', route => route.fulfill({ json: {
			current: { time: Math.floor(Date.now() / 1000), temperature_2m: weather.temperature, weather_code: weather.code, wind_speed_10m: weather.wind }
		} }));
		await page.goto('/home');
		await expect(delivery(page)).toBeVisible();
		await expect(page.locator('.backdrop')).toHaveAttribute('data-weather', weather.theme);
		await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
		await expect(page.locator('.backdrop .night-sky')).toHaveCSS('opacity', '1');
		await expect(page.locator('.backdrop .night-sky')).toHaveCSS('background-image', /linear-gradient/);
		const copy = nightCopy[weather.theme as WeatherTheme];
		await expect(page.locator('.delivery-scene .night-copy')).toHaveText(copy.delivery);
		await expect(page.locator('.newsstand .night-greeting')).toHaveText(copy.greeting);
		await expect(page.locator('.delivery-scene .streetlight')).toHaveCount(2);
	});
}

test('night sky remains static with reduced motion', async ({ page }) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await mockWeather(page);
	await page.goto('/home');
	await expect(page.locator('.greeting')).toContainText('Good ');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await expect(page.locator('.backdrop .night-sky')).toBeVisible();
	await expect(page.locator('.backdrop .night-sky')).toHaveCSS('animation-name', 'none');
	await expect(page.locator('.delivery-scene.play')).toHaveCount(0);
});
