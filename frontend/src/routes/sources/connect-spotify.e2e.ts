import { expect, test, type Page } from '@playwright/test';

/**
 * Connect Spotify (ADR-0111), driven through the real page and the real
 * callback route against the fake API (`tests/fake-api.mjs`). Spotify's own
 * sign-in page is faked at the network edge: the browser is sent to
 * accounts.spotify.com, and the test answers as Spotify would, with a redirect
 * back carrying the `state` it was given. Each spec file has its own session,
 * so its connections are its own.
 */
const API = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;
const SESSION = 'connect-spotify';
const CALLBACK = 'http://localhost:4173/connect/spotify/callback';

type Outcome = 'approve' | 'cancel';

/** What Spotify's page does: send the browser back, approved or cancelled. */
async function spotifyAnswers(page: Page, outcome: Outcome = 'approve') {
	await page.route('https://accounts.spotify.com/**', async (route) => {
		const state = new URL(route.request().url()).searchParams.get('state');
		const query =
			outcome === 'approve' ? `code=fake-code&state=${state}` : `error=access_denied&state=${state}`;
		await route.fulfill({ status: 302, headers: { location: `${CALLBACK}?${query}` } });
	});
}

async function control(body: Record<string, unknown>) {
	const response = await fetch(`${API}/__connections`, {
		method: 'POST',
		headers: { cookie: `tdt_session=${SESSION}`, 'content-type': 'application/json' },
		body: JSON.stringify(body)
	});
	expect(response.ok).toBe(true);
}

async function openSpotify(page: Page) {
	await page.goto('/sources');
	await page.getByText('Add a source', { exact: true }).click();
	await page.locator('.panel').getByRole('button', { name: 'Spotify' }).click();
	return page.locator('.acct');
}

test.beforeEach(async ({ page }) => {
	await control({ configured: true, reset: true });
	await page
		.context()
		.addCookies([{ name: 'tdt_session', value: SESSION, url: 'http://localhost:4173' }]);
});

test('Spotify is a real platform, not "coming soon", and offers Connect first', async ({ page }) => {
	await page.goto('/sources');
	await page.getByText('Add a source', { exact: true }).click();
	const menu = page.locator('.panel');
	await expect(menu.locator('.platform.soon', { hasText: 'Spotify' })).toHaveCount(0);
	await menu.getByRole('button', { name: 'Spotify' }).click();
	const card = page.locator('.acct');
	await expect(card.getByText('New releases from the artists you follow')).toBeVisible();
	await expect(card.getByRole('button', { name: 'Connect Spotify' })).toBeVisible();
	await expect(card.getByText('Connected as')).toHaveCount(0);
	await expect(card.getByText('never your password')).toBeVisible();
});

test('connecting signs in on Spotify and returns connected, with the account named', async ({
	page
}) => {
	await spotifyAnswers(page);
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();

	await page.waitForURL(/\/sources\?connected=spotify/);
	await expect(page.getByRole('status').filter({ hasText: 'Spotify is connected.' })).toBeVisible();
	// The panel reopens on Spotify, so the confirmation is next to the card.
	await expect(page.locator('.acct').getByText('Connected as')).toBeVisible();
	await expect(page.locator('.acct strong', { hasText: 'Ada' })).toBeVisible();
	await expect(page.locator('.acct').getByRole('button', { name: 'Disconnect' })).toBeVisible();
	await expect(page.locator('.acct').getByRole('button', { name: 'Connect Spotify' })).toHaveCount(0);
});

test('no code, state or token is left in the address after the return', async ({ page }) => {
	await spotifyAnswers(page);
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/\/sources\?connected=spotify/);
	const address = page.url();
	expect(address).not.toContain('code=');
	expect(address).not.toContain('state=');
	expect(address).not.toContain('fake-code');
});

test('a connected account adds its Spotify source, named after the account', async ({ page }) => {
	await spotifyAnswers(page);
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/connected=spotify/);

	await page.locator('.acct').getByRole('button', { name: 'Add Spotify source' }).click();
	await expect(page.getByRole('status').filter({ hasText: 'Spotify · Ada' })).toBeVisible();
	// It is listed under its own container with the other sources.
	await expect(page.locator('details.container', { hasText: 'Spotify' })).toBeVisible();
	await expect(page.locator('.row', { hasText: 'Spotify · Ada' })).toBeVisible();
});

test('adding twice does not make a second source', async ({ page }) => {
	await spotifyAnswers(page);
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/connected=spotify/);
	const add = page.locator('.acct').getByRole('button', { name: 'Add Spotify source' });
	await add.click();
	await expect(page.getByRole('status').filter({ hasText: 'Following' })).toBeVisible();
	await add.click();
	await expect(page.getByRole('status').filter({ hasText: 'Already following' })).toBeVisible();
	await expect(page.locator('.row', { hasText: 'Spotify · Ada' })).toHaveCount(1);
});

test('disconnecting asks to reconnect, keeps the source, and reconnecting restores it', async ({
	page
}) => {
	await spotifyAnswers(page);
	let card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/connected=spotify/);
	await page.locator('.acct').getByRole('button', { name: 'Add Spotify source' }).click();
	await expect(page.locator('.row', { hasText: 'Spotify · Ada' })).toBeVisible();

	await page.locator('.acct').getByRole('button', { name: 'Disconnect' }).click();
	card = page.locator('.acct');
	await expect(card.getByText('needs to be connected again')).toBeVisible();
	await expect(card.getByText('keep their settings')).toBeVisible();
	await expect(card.getByRole('button', { name: 'Reconnect Spotify' })).toBeVisible();
	await expect(card.getByRole('button', { name: 'Add Spotify source' })).toHaveCount(0);
	// The source is still there; disconnecting never deletes it.
	await expect(page.locator('.row', { hasText: 'Spotify · Ada' })).toBeVisible();

	await card.getByRole('button', { name: 'Reconnect Spotify' }).click();
	await page.waitForURL(/connected=spotify/);
	await expect(page.locator('.acct').getByText('Connected as')).toBeVisible();
	// Same account, same connection: nothing was added a second time.
	await expect(page.locator('.row', { hasText: 'Spotify · Ada' })).toHaveCount(1);
});

test('cancelling on Spotify says it did not connect and leaves Connect available', async ({
	page
}) => {
	await spotifyAnswers(page, 'cancel');
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/connect_error=connection_refused/);
	await expect(page.getByRole('alert').filter({ hasText: 'Spotify did not connect' })).toBeVisible();
	await expect(page.locator('.acct').getByRole('button', { name: 'Connect Spotify' })).toBeVisible();
	await expect(page.locator('.acct').getByText('Connected as')).toHaveCount(0);
});

test('a return with an unknown or reused state is refused in plain words', async ({ page }) => {
	await page.goto(`${CALLBACK}?code=anything&state=not-a-state-we-issued`);
	await page.waitForURL(/connect_error=invalid_state/);
	await expect(page.getByRole('alert').filter({ hasText: 'expired or was already used' })).toBeVisible();
	await expect(page.locator('.acct').getByText('Connected as')).toHaveCount(0);
});

test('a return with no state at all is refused without asking the API', async ({ page }) => {
	await page.goto(`${CALLBACK}?code=anything`);
	await page.waitForURL(/connect_error=invalid_state/);
	await expect(page.getByRole('alert')).toContainText('expired or was already used');
});

test('one sign-in cannot be completed twice', async ({ page }) => {
	let returned = '';
	await page.route('https://accounts.spotify.com/**', async (route) => {
		const state = new URL(route.request().url()).searchParams.get('state');
		returned = `${CALLBACK}?code=fake-code&state=${state}`;
		await route.fulfill({ status: 302, headers: { location: returned } });
	});
	const card = await openSpotify(page);
	await card.getByRole('button', { name: 'Connect Spotify' }).click();
	await page.waitForURL(/connected=spotify/);

	await page.goto(returned); // the browser's back button, or a replayed link
	await page.waitForURL(/connect_error=invalid_state/);
	await expect(page.getByRole('alert')).toContainText('expired or was already used');
});

test('text in the address never becomes text on the page', async ({ page }) => {
	await page.goto('/sources?connect_error=%3Cb%3Eowned%3C%2Fb%3E&provider=%3Ci%3Ex%3C%2Fi%3E');
	await page.getByText('Add a source', { exact: true }).click();
	await expect(page.locator('.panel')).toContainText('Spotify did not connect. Try again.');
	await expect(page.locator('.panel b')).toHaveCount(0);
	await expect(page.locator('.panel')).not.toContainText('owned');
});

test('when the instance has not set Spotify up, the card says so and offers no Connect', async ({
	page
}) => {
	await control({ configured: false });
	const card = await openSpotify(page);
	await expect(card.getByText('not set up on this instance')).toBeVisible();
	await expect(card.getByRole('button', { name: /Connect Spotify/ })).toHaveCount(0);
});

test('a pasted Spotify link is sent to Connect, not read as a feed', async ({ page }) => {
	await page.goto('/sources');
	await page.getByText('Add a source', { exact: true }).click();
	const field = page.getByLabel('Paste a link');
	await field.fill('https://open.spotify.com/show/1');
	await field.press('Enter');
	await expect(
		page.getByRole('alert').filter({ hasText: 'Spotify is added by connecting your account' })
	).toBeVisible();
});
