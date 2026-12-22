import { expect, test } from '@playwright/test';
import { FAKE_API, collapseLibrary, libraryPanel, librarySpine, resetFakeApi, sessionFor, useSession, session } from './support';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

test('personalizes the writing surface and remembers the desktop workspace', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, {
		headers: { cookie: `tdt_session=${session()}` },
		data: { title: 'My workspace', body: 'A quiet place to write.' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto('/notes', { waitUntil: 'networkidle' });
	const divider = page.getByRole('slider', { name: 'Resize the margin' });
	await divider.press('ArrowRight');
	await expect(divider).toHaveAttribute('aria-valuenow', '400');
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('group', { name: 'Accent', exact: true }).getByRole('button', { name: 'Sage' }).click();
	await page.getByRole('group', { name: 'Writing font', exact: true }).getByRole('button', { name: 'Sans' }).click();
	await page.getByLabel('Text size', { exact: true }).selectOption('22');
	await page.getByRole('button', { name: 'Full width', exact: true }).click();
	const surface = page.locator('.notebook-study');
	await expect(surface).toHaveAttribute('data-accent', 'sage');
	await expect(surface).toHaveAttribute('data-font', 'sans');
	await expect(surface).toHaveAttribute('data-width', 'full');
	await expect(page.locator('.cm-content')).toHaveCSS('font-size', '22px');
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.reload({ waitUntil: 'networkidle' });
	await expect(surface).toHaveAttribute('data-font', 'sans');
	await expect(surface).toHaveAttribute('data-accent', 'sage');
	await expect(surface).toHaveAttribute('data-width', 'full');
	await expect(libraryPanel(page)).toHaveCount(0);
	await expect(librarySpine(page)).toBeVisible();
	await expect(page.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
	await expect(page.locator('.cm-content')).toHaveCSS('font-size', '22px');
	expect(await surface.evaluate((node) => (node as HTMLElement).style.getPropertyValue('--margin-width'))).toBe('400px');
	await page.getByRole('button', { name: 'Read note', exact: true }).click();
	await expect(page.locator('.note-prose').first()).toHaveCSS('font-size', '22px');
	await expect(page.locator('#writing-title')).toHaveCount(1);
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Reset appearance', exact: true }).click();
	await expect(surface).toHaveAttribute('data-font', 'serif');
	await expect(surface).toHaveAttribute('data-width', 'focused');
	await expect(surface).toHaveAttribute('data-accent', 'default');
});

test('optional appearance storage cannot block writing', async ({ page, baseURL, request }) => {
	await request.post(`${FAKE_API}/v1/notes`, {
		headers: { cookie: `tdt_session=${session()}` }, data: { title: 'Still writing' }
	});
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.addInitScript(() => {
		Storage.prototype.getItem = () => { throw new DOMException('Storage blocked', 'SecurityError'); };
		Storage.prototype.setItem = () => { throw new DOMException('Storage blocked', 'SecurityError'); };
	});
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Sage', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Preferences are optional. My words are not.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	const stored = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers: { cookie: `tdt_session=${session()}` } });
	expect((await stored.json()).body).toBe('Preferences are optional. My words are not.');
});

test('account appearance survives a fresh browser without carrying desktop pane geometry', async ({ page, baseURL, browser, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await page.getByRole('button', { name: 'Mono', exact: true }).click();
	await page.getByLabel('Text size', { exact: true }).selectOption('23');
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('slider', { name: 'Resize the margin' }).press('ArrowRight');

	const stored = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers: { cookie: `tdt_session=${session()}` } });
	expect((await stored.json()).preferences).toEqual({ theme: 'night', font: 'mono', size: 23, width: 'focused', accent: 'default', density: 'comfortable', source_mode: false });

	const clean = await browser.newContext({ baseURL, viewport: { width: 390, height: 900 } });
	try {
		await clean.addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
		const mobile = await clean.newPage();
		await mobile.goto('/notes', { waitUntil: 'networkidle' });
		await expect(mobile.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
		await expect(mobile.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
		await expect(libraryPanel(mobile)).toHaveCount(0);
		await expect(librarySpine(mobile)).toBeVisible();
		await expect(mobile.getByRole('button', { name: 'Reference margin', exact: true })).toHaveAttribute('aria-pressed', 'false');
		expect(await mobile.locator('.notebook-study').evaluate((node) => (node as HTMLElement).style.getPropertyValue('--margin-width'))).toBe('380px');
		expect(await mobile.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
	} finally { await clean.close(); }
});

test('accounts in one browser do not share appearance or remembered panes', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.keyboard.press('Escape');
	await collapseLibrary(page);
	await page.getByRole('slider', { name: 'Resize the margin' }).press('ArrowRight');

	await page.context().addCookies([{ name: 'tdt_session', value: `${session()}-b`, url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'light');
	await expect(libraryPanel(page)).toBeVisible();
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '380');
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Sepia', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');

	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(libraryPanel(page)).toHaveCount(0);
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '400');
	const keys = await page.evaluate(() => Object.keys(localStorage).filter((key) => key.startsWith('tdt-notebook-device:')));
	expect(keys.sort()).toEqual(['tdt-notebook-device:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'tdt-notebook-device:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb']);
});

test('legacy appearance needs explicit import and cannot replace saved account choices', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.addInitScript(() => localStorage.setItem('tdt-notebook-view', JSON.stringify({ theme: 'night', font: 'mono', libraryOpen: false, marginWidth: 540 })));
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'light');
	await expect(libraryPanel(page)).toBeVisible();
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Use previous appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
	await expect(page.getByRole('slider', { name: 'Resize the margin' })).toHaveAttribute('aria-valuenow', '380');
	await expect(page.getByRole('button', { name: 'Use previous appearance', exact: true })).toHaveCount(0);
	// Leave the legacy key intact: it may belong to someone else on this device.
	expect(await page.evaluate(() => JSON.parse(localStorage.getItem('tdt-notebook-view')!).marginWidth)).toBe(540);
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await page.getByLabel('Settings', { exact: true }).click();
	await expect(page.getByRole('button', { name: 'Use previous appearance', exact: true })).toHaveCount(0);
});

test('a failed appearance load neither overwrites saved choices nor blocks writing', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}` };
	const appearance = { theme: 'night', font: 'sans', accent: 'sage', size: 22, width: 'full', density: 'compact', source_mode: false };
	await request.put(`${FAKE_API}/v1/notebook/prefs`, { headers: { ...headers, 'if-none-match': '*' }, data: appearance });
	await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'An unavailable preference is not an empty record' } });
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { headers, data: { get: 503 } });
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.getByLabel('Settings', { exact: true }).click();
	await expect(page.getByRole('button', { name: 'Slate', exact: true })).toBeDisabled();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'load-error');
	await page.keyboard.press('Escape');
	await page.getByLabel('Markdown note').click();
	await page.keyboard.type('Writing still saves.');
	await expect(page.locator('[data-unsaved="0"]')).toHaveCount(1);
	await request.post(`${FAKE_API}/__notebook-prefs-status`, { headers, data: { get: 200 } });
	const stored = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers });
	expect((await stored.json()).preferences).toEqual(appearance);
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Retry appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'sans');
	const note = await request.get(`${FAKE_API}/v1/notes/note-1`, { headers });
	expect((await note.json()).body).toBe('Writing still saves.');
});

test('failed appearance saves keep the latest choices for visible retry', async ({ page, baseURL, request }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.route('**/api/notebook/prefs', (route) => route.fulfill({ status: 503, body: '{}' }));
	await page.getByLabel('Settings', { exact: true }).click();
	await page.getByRole('button', { name: 'Slate', exact: true }).click();
	await page.getByRole('button', { name: 'Mono', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'save-error');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
	await expect(page.getByRole('button', { name: 'Retry appearance', exact: true })).toBeVisible();
	const before = await request.get(`${FAKE_API}/v1/notebook/prefs`, { headers: { cookie: `tdt_session=${session()}` } });
	expect((await before.json()).saved).toBe(false);
	await page.unroute('**/api/notebook/prefs');
	await page.getByRole('button', { name: 'Retry appearance', exact: true }).click();
	await expect(page.locator('[data-preference-status]')).toHaveAttribute('data-preference-status', 'saved');
	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-theme', 'night');
	await expect(page.locator('.notebook-study')).toHaveAttribute('data-font', 'mono');
});
