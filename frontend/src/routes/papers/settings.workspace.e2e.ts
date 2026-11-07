import { expect, test } from '@playwright/test';

const PROFILE = '00000000-0000-4000-8000-000000000007';
const API = process.env.FAKE_API_PORT ?? '4180';
const WEB = process.env.WORKSPACE_TEST_PORT ?? '4173';

test('workspace keeps composition visible while opening paper and schedule controls', async ({ page, context, request }) => {
	await request.post(`http://localhost:${API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	await page.goto(`/papers/${PROFILE}/settings`);
	const layout = page.getByRole('region', { name: 'Sections' });
	await expect(layout).toBeVisible();
	await page.getByRole('button', { name: 'Delivery' }).click();
	const delivery = page.getByRole('dialog', { name: 'Delivery' });
	await expect(delivery).toBeVisible();
	await expect(layout).toBeVisible();
	// The floating tools inherit the same ink and paper as the editor.
	const palette = await page.locator('.draft').evaluate((element) => {
		const style = getComputedStyle(element);
		return { paper: style.getPropertyValue('--pp-paper').trim(), ink: style.getPropertyValue('--pp-ink').trim() };
	});
	const deliveryPalette = await delivery.evaluate((element) => {
		const style = getComputedStyle(element);
		return { paper: style.getPropertyValue('--pp-paper').trim(), ink: style.getPropertyValue('--pp-ink').trim() };
	});
	expect(deliveryPalette).toEqual(palette);
	await expect(delivery.getByRole('checkbox').first()).toBeAttached();
	await expect(page.getByTestId('page-settings')).toBeVisible();
	await expect(layout).toBeVisible();
	const cards = page.getByTestId('section-card');
	await cards.first().getByTestId('outline-open').click();
	await expect(cards.nth(1).getByTestId('outline-open')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Source selection', exact: true })).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Layout & appearance', exact: true })).toBeVisible();
	const folio = page.getByTestId('section-folio').first();
	await folio.getByText('Layout & appearance', { exact: true }).click();
	await folio.getByText('Source selection', { exact: true }).click();
	const block = folio.getByTestId('block-summary').first();
	await expect(block.locator('.block-meta')).toBeVisible();
	const sources = folio.getByRole('combobox', { name: 'Search sources for section 1' });
	await sources.fill('Settings test');
	await expect(folio.getByRole('option', { name: 'Settings test source' })).toBeVisible();
	await sources.press('ArrowDown');
	await sources.press('Enter');
	await expect(folio.getByRole('button', { name: 'Remove source Settings test source from section 1' })).toBeVisible();
});

test('search keeps a pin outside the results and ignores a stale answer', async ({ page, context, request }) => {
	await request.post(`http://localhost:${API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	await page.goto(`/papers/${PROFILE}/settings`);
	const details = page.getByTestId('section-folio').first();
	await details.getByText('Source selection', { exact: true }).click();
	const search = details.getByRole('combobox', { name: 'Search sources for section 1' });
	await search.fill('Settings test');
	await details.getByRole('option', { name: 'Settings test source' }).click();
	const name = 'Settings test source';
	await page.route('**/settings/search/sources?*', async (route) => {
		const q = new URL(route.request().url()).searchParams.get('q');
		if (q === 'older') await new Promise((resolve) => setTimeout(resolve, 600));
		const label = q === 'older' ? 'Old answer' : 'New answer';
		await route.fulfill({ json: { items: [{ id: label, alias: label, name: label, tags: [], channels: [] }], next_cursor: null } }).catch(() => {});
	});
	await search.fill('older');
	await page.waitForTimeout(300);
	await search.fill('newer');
	await expect(details.getByText('New answer')).toBeVisible();
	await page.waitForTimeout(700);
	await expect(details.getByText('Old answer')).toHaveCount(0);
	await expect(details.getByRole('button', { name: `Remove source ${name} from section 1` })).toBeVisible();
	await page.getByRole('button', { name: 'Save' }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved');
	await page.reload();
	await page.getByTestId('section-folio').first().getByText('Source selection', { exact: true }).click();
	await expect(page.getByTestId('section-folio').first().getByRole('button', { name: `Remove source ${name} from section 1` })).toBeVisible();
});

test('desktop desk keeps the outline, proof and resizable folio visible', async ({ page, context }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByRole('button', { name: 'Delivery' })).toContainText('Delivery');
	await expect(page.getByRole('button', { name: 'Add a section' })).toBeVisible();
	await page.getByTestId('outline-open').first().click();
	await expect(page.getByTestId('outline-open').nth(1)).toBeVisible();
	const folio = page.getByTestId('section-folio').first();
	await expect(folio).toBeVisible();
	const before = await folio.boundingBox();
	await page.getByRole('separator', { name: 'Resize section editor' }).focus();
	await page.keyboard.press('ArrowLeft');
	const after = await folio.boundingBox();
	expect(after!.width).toBeGreaterThan(before!.width);
	await expect(page.getByRole('complementary', { name: 'The paper, drawn' })).toBeVisible();
});

test('tag suggestions search beyond the first page without changing the draft', async ({ page, context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	await page.route('**/settings/search/tags?*', async (route) => {
		const q = new URL(route.request().url()).searchParams.get('q');
		await route.fulfill({ json: { items: q === 'rare' ? ['Rare Reporting'] : [], next_cursor: null } });
	});
	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByTestId('outline-open').first().click();
	await page.getByTestId('section-folio').first().getByText('Source selection', { exact: true }).click();
	const input = page.getByLabel('Section 1 tags');
	await input.fill('rare');
	await expect(page.getByRole('option', { name: 'Rare Reporting' })).toBeVisible();
	await expect(input).toHaveValue('rare');
});

test('coverage failure stays honest and offers a retry', async ({ page, context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	let attempts = 0;
	await page.route('**/settings/search/coverage', async (route) => {
		attempts++;
		if (attempts === 1) await route.fulfill({ status: 503, json: { code: 'unavailable' } });
		else await route.fulfill({ json: { total: 2, routed: 2, silent: 0, sections: [{ key: 'front', sources: 2 }, { key: 'latest', sources: 2 }] } });
	});
	await page.goto(`/papers/${PROFILE}/settings`);
	await page.getByTestId('outline-open').first().click();
	await page.getByTestId('section-folio').first().getByText('Source selection', { exact: true }).click();
	await page.getByLabel('Section 1 tags').fill('local');
	await page.getByLabel('Section 1 tags').press('Enter');
	await expect(page.getByTestId('coverage')).toContainText('unavailable');
	await page.getByRole('button', { name: 'Retry coverage' }).click();
	await expect(page.getByTestId('coverage')).toContainText('2');
});

test('the source search and plain save work without JavaScript', async ({ browser, request }) => {
	await request.post(`http://localhost:${API}/__layout-reset?profile=${PROFILE}`, {
		headers: { cookie: 'tdt_session=e2e' }
	});
	const context = await browser.newContext({ javaScriptEnabled: false, baseURL: `http://localhost:${WEB}` });
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	const page = await context.newPage();
	await page.goto(`/papers/${PROFILE}/settings`);
	const sourceDetails = page.getByTestId('section-card').first();
	await sourceDetails.getByText('Source selection', { exact: true }).click();
	await sourceDetails.getByRole('searchbox', { name: 'Search sources for section 1' }).fill('Settings test');
	await sourceDetails.getByRole('button', { name: 'Search', exact: true }).click();
	await expect(page).toHaveURL(/source_q=Settings/);
	const searched = page.getByTestId('section-card').first();
	await searched.getByText('Source selection', { exact: true }).click();
	await searched.getByRole('checkbox', { name: 'Settings test source' }).check();
	await page.getByRole('button', { name: 'Save changes', exact: true }).click();
	await expect(page.getByTestId('save-hint')).toContainText('Saved');
	const stored = await request.get(`http://localhost:${API}/v1/profiles/${PROFILE}/layout`, { headers: { cookie: 'tdt_session=e2e' } });
	expect((await stored.json()).layout.sections[0].feed.aliases).toContain('Settings test source');
	await context.close();
});

test('workspace fits a narrow screen', async ({ page, context }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${WEB}` }]);
	await page.goto(`/papers/${PROFILE}/settings`);
	await expect(page.getByRole('button', { name: 'Delivery' })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Save changes' })).toBeVisible();
	const outline = await page.getByTestId('outline').boundingBox();
	const preview = await page.getByTestId('drawn-preview').boundingBox();
	expect(outline!.y).toBeLessThan(preview!.y);
	await page.getByTestId('outline-open').first().click();
	await page.getByTestId('section-folio').first().getByText('Layout & appearance', { exact: true }).click();
	await page.getByTestId('block-open').first().click();
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
