import { expect, test } from '@playwright/test';

test('source actions are exclusive per source and independent across sources', async ({ page, context, baseURL }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: baseURL! }]);
	await page.goto('/sources');
	const rows = page.locator('.row').filter({ has: page.locator('form[action*="fetchNow"]') });
	expect(await rows.count()).toBeGreaterThanOrEqual(2);
	const first = rows.nth(0);
	const second = rows.nth(1);
	await first.locator('summary').click();

	const releases: (() => void)[] = [];
	await page.route('**/sources?/**', async (route) => {
		if (route.request().method() !== 'POST') return route.continue();
		await new Promise<void>((resolve) => releases.push(resolve));
		await route.continue();
	});

	await first.getByRole('button', { name: 'Fetch now' }).click({ noWaitAfter: true });
	await expect(first.getByRole('button', { name: 'Fetching…' })).toBeDisabled();
	await expect(first.getByRole('button', { name: 'Remove', exact: true })).toBeDisabled();
	await expect(second.getByRole('button', { name: 'Fetch now' })).toBeEnabled();
	await first.locator('summary').click();
	await second.getByRole('button', { name: 'Fetch now' }).click({ noWaitAfter: true });
	await expect(second.getByRole('button', { name: 'Fetching…' })).toBeDisabled();
	await expect.poll(() => releases.length).toBe(2);

	releases[0]();
	await expect(first.getByRole('button', { name: 'Fetch now' })).toBeEnabled();
	await expect(second.getByRole('button', { name: 'Fetching…' })).toBeDisabled();
	releases[1]();
	await expect(second.getByRole('button', { name: 'Fetch now' })).toBeEnabled();
});

test('a pending removal blocks fetch until the action finishes', async ({ page, context, baseURL }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: baseURL! }]);
	await page.goto('/sources');
	const row = page.locator('.row').filter({ has: page.locator('form[action*="fetchNow"]') }).first();
	await row.locator('summary').click();
	let release!: () => void;
	await page.route('**/sources?/removeSource', async (route) => {
		await new Promise<void>((resolve) => { release = resolve; });
		await route.fulfill({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify({ type: 'success', status: 200 })
		});
	});
	await row.getByRole('button', { name: 'Remove', exact: true }).click({ noWaitAfter: true });
	await expect(row.getByRole('button', { name: 'Fetch now' })).toBeDisabled();
	await expect(row.getByRole('button', { name: 'Remove', exact: true })).toBeDisabled();
	await expect.poll(() => typeof release).toBe('function');
	release();
	await expect(row.getByRole('button', { name: 'Fetch now' })).toBeEnabled();
});

for (const width of [390, 1200]) {
	test(`opening source setup keeps the toolbar stable at ${width}px`, async ({ page, context, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: baseURL! }]);
		await page.goto('/sources');
		const button = page.locator('.source-toolbar summary');
		const search = page.getByRole('searchbox', { name: 'Search your sources' });
		await expect(search).toBeVisible();
		const beforeButton = await button.boundingBox();
		const beforeSearch = await search.boundingBox();
		await button.click();
		await expect(page.getByLabel('Paste a link')).toBeVisible();
		const afterButton = await button.boundingBox();
		const afterSearch = await search.boundingBox();
		expect(afterButton?.x).toBe(beforeButton?.x);
		expect(afterButton?.y).toBe(beforeButton?.y);
		expect(afterSearch?.x).toBe(beforeSearch?.x);
		expect(afterSearch?.y).toBe(beforeSearch?.y);
		await search.click();
		await expect(search).toBeFocused();
	});
}
