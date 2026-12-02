import { expect, test, type Page } from '@playwright/test';

// Run against a separately started SvelteKit server backed by the real API and
// database, using a disposable account. The default Playwright server is fake.
const origin = process.env.TDT_REAL_E2E_URL;
const username = process.env.TDT_REAL_E2E_USERNAME;
const password = process.env.TDT_REAL_E2E_PASSWORD;

test('account Night appearance follows a login in a fresh browser context', async ({ browser }) => {
	test.skip(!origin || !username || !password, 'Requires TDT_REAL_E2E_URL, TDT_REAL_E2E_USERNAME and TDT_REAL_E2E_PASSWORD for a disposable real-backend account');

	async function login(page: Page, navigate = true) {
		if (navigate) await page.goto(`${origin}/login`);
		await page.locator('input[name="username"]').fill(username!);
		await page.locator('input[name="password"]').fill(password!);
		await page.getByRole('button', { name: 'Settle in' }).click();
		await expect(page).not.toHaveURL(/\/login/);
	}

	const first = await browser.newContext();
	const fresh = await browser.newContext();
	try {
		const page = await first.newPage();
		await login(page);
		await page.goto(`${origin}/profile`);
		const appearance = page.getByLabel('Appearance', { exact: true });
		await expect(appearance).toBeEnabled();
		// Force a change to Day before saving Night, even when Day is already selected.
		const values = await appearance.inputValue() === 'day' ? ['night', 'day', 'night'] : ['day', 'night'];
		for (const value of values) {
			const saved = page.waitForResponse((response) =>
				response.request().method() === 'PUT' &&
				new URL(response.url()).pathname.includes('appearance') &&
				response.ok()
			);
			await appearance.selectOption(value);
			await saved;
		}
		await expect(page.locator('body')).toHaveAttribute('data-time', 'night');

		const second = await fresh.newPage();
		const initial = second.waitForResponse((response) =>
			new URL(response.url()).pathname === '/api/appearance/prefs' && response.status() === 401
		);
		await second.goto(`${origin}/login`);
		await initial;
		await second.evaluate(() => { (window as Window & { appearanceMount?: boolean }).appearanceMount = true; });
		await login(second, false);
		expect(await second.evaluate(() => (window as Window & { appearanceMount?: boolean }).appearanceMount)).toBe(true);
		await expect(second.locator('body')).toHaveAttribute('data-time', 'night');
		await second.goto(`${origin}/profile`);
		await expect(second.getByLabel('Appearance', { exact: true })).toHaveValue('night');
		await expect(second.locator('body')).toHaveAttribute('data-time', 'night');
	} finally {
		await first.close();
		await fresh.close();
	}
});
