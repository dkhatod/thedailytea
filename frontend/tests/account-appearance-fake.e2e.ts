import { expect, test } from '@playwright/test';

const fakeApi = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;

test('Night follows a fixture account into a fresh browser context', async ({ page, browser, baseURL, request }, testInfo) => {
	// The stand-in accepts fixture cookies; it does not authenticate a login.
	const session = `appearance-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const headers = { cookie: `tdt_session=${session}` };
	const reset = await request.post(`${fakeApi}/__reset`, { headers });
	expect(reset.ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await page.goto('/profile');
	const appearance = page.getByLabel('Appearance', { exact: true });
	await expect(appearance).toBeEnabled();
	await expect(appearance).toHaveValue('auto');
	const saved = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'PUT'
	);
	await appearance.selectOption('night');
	expect((await saved).ok()).toBe(true);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	const stored = await request.get(`${fakeApi}/v1/me/appearance`, { headers });
	expect(stored.ok()).toBe(true);
	expect(await stored.json()).toEqual({ user_id: 'a', write_token: `appearance-${session}`, saved: true, preferences: { time_preference: 'night' } });

	const fresh = await browser.newContext({ baseURL });
	try {
		const second = await fresh.newPage();
		// Verify the new context has no copied browser storage before app startup.
		await second.goto('/login');
		expect(await second.evaluate(() => Object.keys(localStorage))).toEqual([]);
		await fresh.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
		const loaded = second.waitForResponse((response) =>
			new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'GET' && response.ok()
		);
		await second.goto('/profile');
		const response = await loaded;
		expect(response.ok()).toBe(true);
		expect(await response.json()).toEqual({ user_id: 'a', write_token: `appearance-${session}`, saved: true, preferences: { time_preference: 'night' } });
		await expect(second.getByLabel('Appearance', { exact: true })).toHaveValue('night');
		await expect(second.locator('body')).toHaveAttribute('data-time', 'night');
	} finally {
		await fresh.close();
	}
});
