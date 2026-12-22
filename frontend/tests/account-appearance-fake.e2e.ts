import { expect, test } from '@playwright/test';

const fakeApi = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;

test('Night follows a fixture account into a fresh browser context', async ({ page, browser, baseURL, request }, testInfo) => {
	// The stand-in accepts fixture cookies; it does not authenticate a login.
	const session = `appearance-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const headers = { cookie: `tdt_session=${session}` };
	const reset = await request.post(`${fakeApi}/__reset`, { headers });
	expect(reset.ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await page.goto('/account');
	const appearance = page.getByLabel('Appearance', { exact: true });
	await expect(appearance).toBeEnabled();
	await expect(appearance).toHaveValue('auto');
	const saved = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'PUT'
	);
	await appearance.selectOption('night');
	expect((await saved).ok()).toBe(true);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	const stored = await request.get(`${fakeApi}/v1/account/appearance`, { headers });
	expect(stored.ok()).toBe(true);
	expect(stored.headers()['etag']).toBeTruthy();
	expect(await stored.json()).toEqual({ user_id: 'a', saved: true, preferences: { time_preference: 'night' } });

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
		await second.goto('/account');
		const response = await loaded;
		expect(response.ok()).toBe(true);
		expect(response.headers()['etag']).toBeTruthy();
		expect(await response.json()).toEqual({ user_id: 'a', saved: true, preferences: { time_preference: 'night' } });
		await expect(second.getByLabel('Appearance', { exact: true })).toHaveValue('night');
		await expect(second.locator('body')).toHaveAttribute('data-time', 'night');
	} finally {
		await fresh.close();
	}
});

test('enhanced login refreshes the mounted provider for the signed-in account', async ({ page, baseURL, request }, testInfo) => {
	const session = `appearance-login-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const headers = { cookie: `tdt_session=${session}` };
	expect((await request.post(`${fakeApi}/__reset`, { headers })).ok()).toBe(true);
	expect((await request.put(`${fakeApi}/v1/account/appearance`, { headers: { ...headers, 'if-none-match': '*' }, data: { time_preference: 'night' } })).ok()).toBe(true);

	const initial = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.status() === 401
	);
	await page.goto('/login');
	await initial;
	await page.evaluate(() => { (window as Window & { appearanceMount?: boolean }).appearanceMount = true; });
	// Stand in for the enhanced action response; the fixture API does not implement login.
	await page.route('**/login', async (route) => {
		if (route.request().method() !== 'POST') return route.continue();
		await route.fulfill({
			status: 200,
			headers: { 'content-type': 'application/json', 'set-cookie': `tdt_session=${session}; Path=/; HttpOnly; SameSite=Lax` },
			body: JSON.stringify({ type: 'redirect', status: 303, location: '/home' })
		});
	});
	await page.locator('input[name="username"]').fill('reader');
	await page.locator('input[name="password"]').fill('password');
	const loaded = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'GET' && response.ok()
	);
	await page.getByRole('button', { name: 'Settle in' }).click();
	await expect(page).toHaveURL(`${baseURL}/home`);
	expect((await loaded).ok()).toBe(true);
	expect(await page.evaluate(() => (window as Window & { appearanceMount?: boolean }).appearanceMount)).toBe(true);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
});

test('navigation keeps a pending appearance selection until it is saved', async ({ page, baseURL, request }, testInfo) => {
	const session = `appearance-navigation-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const headers = { cookie: `tdt_session=${session}` };
	expect((await request.post(`${fakeApi}/__reset`, { headers })).ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await page.goto('/account');
	const appearance = page.getByLabel('Appearance', { exact: true });
	await expect(appearance).toBeEnabled();

	const { promise: pending, resolve: release } = Promise.withResolvers<void>();
	await page.route('**/api/appearance/prefs', async (route) => {
		if (route.request().method() === 'PUT') await pending;
		await route.continue();
	});
	const saving = page.waitForRequest((req) =>
		new URL(req.url()).pathname === '/api/appearance/prefs' && req.method() === 'PUT'
	);
	await appearance.selectOption('night');
	await saving;
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'My Sources', exact: true }).click();
	await expect(page).toHaveURL(/\/sources$/);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	const saved = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'PUT'
	);
	const refreshed = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.request().method() === 'GET' && response.ok()
	);
	release();
	expect((await saved).ok()).toBe(true);
	expect((await refreshed).ok()).toBe(true);
	await expect.poll(async () => (await (await request.get(`${fakeApi}/v1/account/appearance`, { headers })).json()).preferences.time_preference).toBe('night');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
});

test('a failed pending save remains visible after navigation refreshes appearance', async ({ page, baseURL, request }, testInfo) => {
	const session = `appearance-failed-navigation-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	expect((await request.post(`${fakeApi}/__reset`, { headers: { cookie: `tdt_session=${session}` } })).ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await page.goto('/account');
	await expect(page.getByLabel('Appearance', { exact: true })).toBeEnabled();

	const { promise: pending, resolve: release } = Promise.withResolvers<void>();
	await page.route('**/api/appearance/prefs', async (route) => {
		if (route.request().method() === 'PUT') {
			await pending;
			await route.fulfill({ status: 503, json: { code: 'unavailable' } });
		} else await route.continue();
	});
	const saving = page.waitForRequest((req) =>
		new URL(req.url()).pathname === '/api/appearance/prefs' && req.method() === 'PUT'
	);
	await page.getByLabel('Appearance', { exact: true }).selectOption('night');
	await saving;
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'My Sources', exact: true }).click();
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Account', exact: true }).click();
	await expect(page.getByLabel('Appearance', { exact: true })).toBeDisabled();
	release();
	await expect(page.getByLabel('Appearance', { exact: true })).toBeEnabled();
	await expect(page.getByLabel('Appearance', { exact: true })).toHaveValue('auto');
	await expect(page.getByRole('alert')).toContainText('Could not save appearance');
});

test('navigation disables appearance edits until the active account is known', async ({ page, baseURL, request }, testInfo) => {
	const session = `appearance-account-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const other = `${session}-b`;
	const headers = { cookie: `tdt_session=${session}` };
	const otherHeaders = { cookie: `tdt_session=${other}` };
	expect((await request.post(`${fakeApi}/__reset`, { headers })).ok()).toBe(true);
	expect((await request.put(`${fakeApi}/v1/account/appearance`, { headers: { ...otherHeaders, 'if-none-match': '*' }, data: { time_preference: 'night' } })).ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	const initial = page.waitForResponse((response) =>
		new URL(response.url()).pathname === '/api/appearance/prefs' && response.ok()
	);
	await page.goto('/sources');
	await initial;
	await page.context().addCookies([{ name: 'tdt_session', value: other, url: baseURL! }]);
	const { promise: pending, resolve: release } = Promise.withResolvers<void>();
	await page.route('**/api/appearance/prefs', async (route) => {
		if (route.request().method() === 'GET') await pending;
		await route.continue();
	});
	const loading = page.waitForRequest((req) =>
		new URL(req.url()).pathname === '/api/appearance/prefs' && req.method() === 'GET'
	);
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Account', exact: true }).click();
	await loading;
	const appearance = page.getByLabel('Appearance', { exact: true });
	await expect(appearance).toBeDisabled();
	release();
	await expect(appearance).toBeEnabled();
	await expect(appearance).toHaveValue('night');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
});

test('navigation during conflict recovery reloads the latest account', async ({ page, baseURL, request }, testInfo) => {
	const session = `appearance-conflict-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	expect((await request.post(`${fakeApi}/__reset`, { headers: { cookie: `tdt_session=${session}` } })).ok()).toBe(true);
	await page.context().addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
	await page.goto('/account');
	const appearance = page.getByLabel('Appearance', { exact: true });
	await expect(appearance).toBeEnabled();

	const { promise: pending, resolve: release } = Promise.withResolvers<void>();
	let reads = 0;
	let writes = 0;
	await page.route('**/api/appearance/prefs', async (route) => {
		if (route.request().method() === 'PUT') {
			writes++;
			await route.fulfill({ status: 412, json: { code: 'precondition_failed' } });
			return;
		}
		reads++;
		if (reads === 1) {
			await pending;
			await route.fulfill({ json: { user_id: 'intermediate', saved: true, preferences: { time_preference: 'day' } }, headers: { etag: '"intermediate"' } });
		} else {
			await route.fulfill({ json: { user_id: 'latest', saved: true, preferences: { time_preference: 'night' } }, headers: { etag: '"latest"' } });
		}
	});
	const reconciling = page.waitForRequest((req) =>
		new URL(req.url()).pathname === '/api/appearance/prefs' && req.method() === 'GET'
	);
	await appearance.selectOption('night');
	await reconciling;
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'My Sources', exact: true }).click();
	await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Account', exact: true }).click();
	await expect(page.getByLabel('Appearance', { exact: true })).toBeDisabled();
	release();
	await expect(page.getByLabel('Appearance', { exact: true })).toHaveValue('night');
	await expect(page.getByLabel('Appearance', { exact: true })).toBeEnabled();
	await expect(page.getByRole('alert')).toContainText('Your session changed');
	expect(reads).toBe(2);
	expect(writes).toBe(1);
});
