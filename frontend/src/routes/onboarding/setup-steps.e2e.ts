import { expect, test, type Page } from '@playwright/test';

/**
 * Setup's three steps (issue 109): sources, delivery, review. Against the fake
 * API's per-session setup paper (two starters, its own schedule) and its fake
 * Spotify. Nothing here should ever land on /sources.
 */
const API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;
const CALLBACK = 'http://localhost:4173/connect/spotify/callback';

let session = '';

test.beforeEach(async ({ context, request }, testInfo) => {
	session = `setup-${testInfo.testId}-${testInfo.retry}`;
	await context.addCookies([{ name: 'tdt_session', value: session, url: 'http://localhost:4173' }]);
	for (const path of ['/__setup', '/__reset']) {
		const response = await request.post(`${API}${path}`, { headers: { cookie: `tdt_session=${session}` } });
		expect(response.ok()).toBe(true);
	}
	const connections = await request.post(`${API}/__connections`, {
		headers: { cookie: `tdt_session=${session}`, 'content-type': 'application/json' },
		data: { configured: true, reset: true }
	});
	expect(connections.ok()).toBe(true);
});

/** Fails the test if any navigation lands on the Sources page. */
function neverSources(page: Page) {
	page.on('framenavigated', (frame) => {
		if (frame === page.mainFrame()) expect(new URL(frame.url()).pathname).not.toBe('/sources');
	});
}

test('setup opens on the sources step, with each starter saying what it is', async ({ page }) => {
	await page.goto('/onboarding');
	await expect(page.getByText('Step 1 of 3')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Pick what goes in your paper' })).toBeVisible();
	const starters = page.getByRole('list', { name: 'Starter sources' });
	await expect(starters.locator('strong', { hasText: 'Platformer' })).toBeVisible();
	await expect(starters.getByText('Technology and the platforms that shape it.')).toBeVisible();
	await expect(starters.getByText('Substack newsletter · platformer.news')).toBeVisible();
	// None of the source manager's tools.
	await expect(page.getByText('Fetch now')).toHaveCount(0);
	await expect(page.getByText('Not fetched', { exact: false })).toHaveCount(0);
	await expect(page.getByText('Your paper has 2 sources.')).toBeVisible();
});

test('a starter can be removed and added back, staying on this step', async ({ page }) => {
	neverSources(page);
	await page.goto('/onboarding');
	await page.getByRole('button', { name: 'Remove Doomberg' }).click();
	await expect(page.getByText('Your paper has 1 source.')).toBeVisible();
	await expect(page.getByRole('status')).toContainText('Removed Doomberg');
	await page.getByRole('button', { name: 'Add back Doomberg' }).click();
	await expect(page.getByText('Your paper has 2 sources.')).toBeVisible();
	await expect(page).toHaveURL(/\/onboarding/);
});

test('Other sources opens the same platforms as the Sources page', async ({ page }) => {
	await page.goto('/onboarding');
	const panel = page.locator('.panel');
	await expect(panel).toBeHidden();
	await page.getByText('Other sources', { exact: true }).click();
	for (const name of ['Substack', 'Local events', 'Spotify']) {
		await expect(panel.getByRole('button', { name })).toBeVisible();
	}
	await panel.getByRole('button', { name: 'Local events' }).click();
	const add = panel.locator('.card', { hasText: 'AllEvents' }).getByRole('link', { name: 'Add', exact: true });
	// Its setup card opens inside the step, not on the Sources page.
	await expect(add).toHaveAttribute('href', '/onboarding?step=sources&setup=all_events');
	await add.click();
	await page.waitForURL(/\/onboarding\?step=sources&setup=all_events/);
	await expect(page.getByLabel('City', { exact: true }).first()).toBeVisible();
});

test('a pasted plugin link opens its setup card inside the step', async ({ page }) => {
	neverSources(page);
	await page.goto('/onboarding');
	await page.getByText('Other sources', { exact: true }).click();
	await page.getByLabel('Paste a link').fill('https://allevents.in/blacksburg');
	await page.getByRole('button', { name: 'Add', exact: true }).click();
	await page.waitForURL(/\/onboarding\?step=sources&setup=all_events/);
	await expect(page.getByLabel('City', { exact: true }).first()).toHaveValue(
		'https://allevents.in/blacksburg'
	);
});

test('Connect Spotify signs in and comes back to the sources step', async ({ page }) => {
	await page.route('https://accounts.spotify.com/**', async (route) => {
		const state = new URL(route.request().url()).searchParams.get('state');
		await route.fulfill({ status: 302, headers: { location: `${CALLBACK}?code=c&state=${state}` } });
	});
	await page.goto('/onboarding');
	// The same panel as the Sources page's "Add a source": Spotify is one of its platforms.
	await page.getByText('Other sources', { exact: true }).click();
	await page.locator('.panel').getByRole('button', { name: 'Spotify' }).click();
	const card = page.locator('.acct');
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/\/onboarding\?step=sources&connected=spotify/);
	// Back on the step, the panel is open on Spotify with the notice beside the card.
	await expect(page.getByRole('status').filter({ hasText: 'Spotify is connected.' })).toBeVisible();
	await expect(page.locator('.acct').getByText('Connected as')).toBeVisible();
});

test('delivery saves the days and time, and the review shows them', async ({ page }) => {
	neverSources(page);
	await page.goto('/onboarding');
	await page.getByRole('link', { name: 'Continue' }).click();
	await expect(page.getByRole('heading', { name: 'When should it arrive?' })).toBeVisible();
	await expect(page.getByText('America/New_York')).toBeVisible();
	for (const day of ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']) {
		await page.getByLabel(day).uncheck();
	}
	await page.getByLabel('Saturday').check();
	await page.getByLabel('Sunday').check();
	await page.getByLabel('Time').fill('09:30');
	await page.getByRole('button', { name: 'Continue' }).click();
	await page.waitForURL(/\/onboarding\?step=review/);
	await expect(page.getByText('Weekends at 9:30 AM')).toBeVisible();
	await expect(page.getByText('2: Platformer, Doomberg')).toBeVisible();

	// Back to delivery: the choice is still there.
	await page.getByRole('link', { name: 'Change' }).nth(1).click();
	await expect(page.getByLabel('Saturday')).toBeChecked();
	await expect(page.getByLabel('Monday')).not.toBeChecked();
});

test('delivery asks for at least one day', async ({ page }) => {
	await page.goto('/onboarding?step=delivery');
	for (const day of ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']) {
		await page.getByLabel(day).uncheck();
	}
	await page.getByRole('button', { name: 'Continue' }).click();
	await expect(page.getByRole('alert')).toContainText('Pick at least one day.');
});

test('skip setup goes straight to making the paper', async ({ page }) => {
	await page.goto('/onboarding');
	await page.getByRole('button', { name: 'Skip setup and make my paper' }).click();
	await expect(page.locator('.preparing-scene')).toBeVisible({ timeout: 15_000 });
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('every step still works as plain forms', async ({ page }) => {
		await page.goto('/onboarding');
		await page.getByRole('button', { name: 'Remove Platformer' }).click();
		await expect(page.getByText('Your paper has 1 source.')).toBeVisible();
		await page.getByRole('link', { name: 'Continue' }).click();
		await page.getByLabel('Time').fill('08:15');
		await page.getByRole('button', { name: 'Continue' }).click();
		await expect(page.getByText('Weekdays at 8:15 AM')).toBeVisible();
		await expect(page.getByRole('button', { name: 'Make my paper' })).toBeVisible();
	});
});
