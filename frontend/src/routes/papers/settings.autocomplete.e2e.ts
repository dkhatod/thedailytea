import { test, expect } from '@playwright/test';

const SETTINGS = '/papers/00000000-0000-4000-8000-000000000007/settings';

test.beforeEach(async ({ context }) => {
	const port = process.env.WORKSPACE_TEST_PORT ?? '4173';
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${port}` }]);
});

test('tag and source suggestions appear on search, support keyboard selection, and stay selected', async ({ page }) => {
	await page.route('**/settings/search/tags?*', (route) => route.fulfill({ json: { items: ['Technology'], next_cursor: null } }));
	await page.route('**/settings/search/sources?*', (route) => route.fulfill({ json: { items: [{ id: 'test-source', alias: 'test-source', name: 'Test Source', tags: [], channels: [] }], next_cursor: null } }));
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	await folio.getByText('Source selection', { exact: true }).click();
	const tags = folio.getByRole('combobox', { name: 'Section 1 tags' });
	const sources = folio.getByRole('combobox', { name: 'Search sources for section 1' });
	await expect(folio.getByRole('listbox')).toHaveCount(0);
	await expect(folio.getByText('Separate tags with commas.')).toHaveCount(0);
	await tags.fill('Tech');
	await expect(folio.getByRole('option', { name: 'Technology' })).toBeVisible();
	await tags.press('ArrowDown');
	await tags.press('Enter');
	await expect(folio.getByRole('button', { name: 'Remove tag Technology from section 1' })).toBeVisible();
	await sources.fill('Test');
	await expect(folio.getByRole('option', { name: 'Test Source' })).toBeVisible();
	await sources.press('ArrowDown');
	await sources.press('Enter');
	await expect(folio.getByRole('button', { name: 'Remove source Test Source from section 1' })).toBeVisible();
	await expect(folio.getByRole('listbox')).toHaveCount(0);
	await expect(folio.locator('input[name="sections.0.tags"]')).toHaveValue(/Technology/);
	await expect(folio.locator('input[name="sections.0.sources"][value="test-source"]')).toHaveCount(1);
});

test('source search ignores old results and paginates on demand', async ({ page }) => {
	await page.route('**/settings/search/sources?*', async (route) => {
		const url = new URL(route.request().url());
		if (url.searchParams.get('q') === 'old') await new Promise((resolve) => setTimeout(resolve, 600));
		const name = url.searchParams.has('cursor') ? 'Second source' : url.searchParams.get('q') === 'old' ? 'Old source' : 'New source';
		await route.fulfill({ json: { items: [{ id: name, alias: name, name, tags: [], channels: [] }], next_cursor: name === 'New source' ? 'next' : null } }).catch(() => {});
	});
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	await folio.getByText('Source selection', { exact: true }).click();
	const search = folio.getByRole('combobox', { name: 'Search sources for section 1' });
	await search.fill('old');
	await page.waitForTimeout(250);
	await search.fill('new');
	await expect(folio.getByRole('option', { name: 'New source' })).toBeVisible();
	await page.waitForTimeout(650);
	await expect(folio.getByRole('option', { name: 'Old source' })).toHaveCount(0);
	await folio.getByRole('button', { name: 'Show more' }).click();
	await expect(folio.getByRole('option', { name: 'Second source' })).toBeVisible();
});

test('section actions offer a quiet keyboard-accessible move menu', async ({ page }) => {
	await page.goto(SETTINGS);
	const rows = page.getByTestId('section-card');
	const firstName = await rows.first().getByTestId('section-name').textContent();
	await rows.first().getByRole('button', { name: /Section actions/ }).click();
	await rows.first().getByRole('button', { name: /Move .* down/ }).click();
	await expect(rows.nth(1).getByTestId('section-name')).toHaveText(firstName!);
});

test('section and block handles reorder by dragging', async ({ page }) => {
	await page.goto(SETTINGS);
	const rows = page.getByTestId('section-card');
	const name = await rows.first().getByTestId('section-name').textContent();
	await expect(rows.first().getByRole('button', { name: /Drag .* to reorder/ })).toHaveCount(0);
	await rows.first().getByTestId('section-name').dragTo(rows.nth(1).getByTestId('section-name'));
	await expect(rows.nth(1).getByTestId('section-name')).toHaveText(name!);
	const folio = page.getByRole('complementary', { name: `Edit ${name}` });
	await folio.getByText('Layout & appearance', { exact: true }).click();
	const blocks = folio.locator('.settings-block');
	const secondBlock = await blocks.nth(1).getByTestId('block-summary').locator('strong').textContent();
	// The folio scrolls inside itself and the sticky save bar covers the foot of
	// that scroll, so the drag is walked by hand: scroll the handle into view
	// once, then move the pointer without letting a hover re-scroll the list
	// mid-gesture. Dropping upward keeps both blocks clear of the bar.
	const handle = blocks.nth(1).getByRole('button', { name: /Drag .* to reorder/ });
	await handle.scrollIntoViewIfNeeded();
	const from = await handle.boundingBox();
	const onto = await blocks.first().boundingBox();
	await page.mouse.move(from!.x + from!.width / 2, from!.y + from!.height / 2);
	await page.mouse.down();
	for (let step = 1; step <= 8; step += 1) {
		await page.mouse.move(from!.x + from!.width / 2, from!.y + from!.height / 2 + ((onto!.y + 18 - (from!.y + from!.height / 2)) * step) / 8);
	}
	await page.mouse.up();
	await expect(blocks.first().getByTestId('block-summary').locator('strong')).toHaveText(secondBlock!);
});

test('block actions reorder without opening the block', async ({ page }) => {
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	await folio.getByText('Layout & appearance', { exact: true }).click();
	const blocks = folio.locator('.settings-block');
	const firstName = await blocks.first().getByTestId('block-summary').locator('strong').textContent();
	await blocks.first().getByRole('button', { name: /Block actions/ }).click();
	await blocks.first().getByRole('button', { name: /Move .* down/ }).click();
	await expect(blocks.nth(1).getByTestId('block-summary').locator('strong')).toHaveText(firstName!);
});

test('a new tag is committed when the reader leaves the field', async ({ page }) => {
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	await folio.getByText('Source selection', { exact: true }).click();
	const tags = folio.getByRole('combobox', { name: 'Section 1 tags' });
	await tags.fill('A new tag');
	await folio.getByText('Length and look-back', { exact: true }).click();
	await expect(folio.getByRole('button', { name: 'Remove tag A new tag from section 1' })).toBeVisible();
	await expect(folio.locator('input[name="sections.0.tags"]')).toHaveValue(/A new tag/);
});
