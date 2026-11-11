import { expect, test } from '@playwright/test';
import { mockWeather, skipEntrance } from './homepage-support';

test.beforeEach(async ({ context, request, baseURL }, testInfo) => {
	const session = `shared-night-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const response = await request.put(`http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`, {
		headers: { cookie: `tdt_session=${session}`, 'x-appearance-token': `appearance-${session}` },
		data: { time_preference: 'night' }
	});
	expect(response.ok()).toBe(true);
	await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await context.addInitScript(() => {
		const cached = JSON.stringify({ version: 1, value: 'night' });
		localStorage.setItem('dailytea-appearance-last-v1', cached);
		localStorage.setItem('dailytea-appearance-v1:a', cached);
	});
});

for (const path of ['/home', '/archive', '/profile', '/sources']) {
	test(`night shell and masthead on ${path}`, async ({ page }) => {
		await mockWeather(page);
		await page.goto(path);
		await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
		if (path === '/home') await skipEntrance(page);
		await expect(page.locator('.mastbar .brand')).toHaveCSS('color', 'rgb(244, 232, 207)');
		await expect(page.locator('.app-content')).toHaveCSS('background-image', /rgb\(21, 15, 11\)/);
		if (path === '/archive') {
			await expect(page.locator('.archive .hello h2')).toHaveCSS('color', 'rgb(244, 232, 207)');
			const sheet = page.locator('.archive .cover, .archive .row, .archive .empty').first();
			await expect(sheet).toHaveCSS('color', 'rgb(63, 36, 23)');
		}
		if (path === '/profile') {
			await expect(page.locator('.profile-desk main h1')).toHaveCSS('color', 'rgb(244, 232, 207)');
		}
		if (path === '/sources') {
			await expect(page.locator('.sources-desk .head h1')).toHaveCSS('color', 'rgb(244, 232, 207)');
		}
	});
}
