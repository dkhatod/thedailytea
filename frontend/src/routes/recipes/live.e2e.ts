import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';

/**
 * The live desk: one read, then answers (ADR-0069).
 *
 * The point of this case is the cost, not the pixels: after the page is read,
 * picking a field or typing a selector must never fetch the page again. The
 * stand-in API counts both calls, so "no second read" is a number here.
 */

test.beforeEach(async ({ context }) => {
	await context.addCookies([
		{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }
	]);
});

async function calls(page: import('@playwright/test').Page) {
	const response = await page.request.get('/__recipe-calls');
	return (await response.json()) as { inspections: number; probes: number };
}

test('a saved recipe opens with its page already read, and answers a pick without reading again @smoke', async ({
	page
}) => {
	// Only this case counts, so another file's traffic cannot skew the numbers.
	let reads = 0;
	page.on('request', (request) => {
		if (request.url().includes('/api/recipes/inspect')) reads += 1;
	});

	await page.goto('/recipes');
	await expect(page.getByRole('heading', { name: 'The Recipe Box' })).toBeVisible();

	// The workspace, not the masthead: a back link and its own chrome.
	await expect(page.getByRole('link', { name: /My sources/ })).toBeVisible();

	// Read once, on arrival.
	await expect(page.getByText('12 stories on this page')).toBeVisible();
	await expect(page.getByRole('heading', { name: 'Harbour plan, story 1' })).toBeVisible();
	expect(reads).toBe(1);

	// What the page offers is a choice, and the value it would read is shown.
	const blocks = page.getByRole('list', { name: 'Repeated blocks on this page' });
	await expect(blocks.getByRole('button', { name: /harbour plan/ })).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(blocks.getByRole('button', { name: /Letters to the editor/ })).toBeVisible();

	// Picking the title fills the field and re-reads nothing.
	const titleRow = page.locator('.field-row[data-key="title"]');
	await titleRow.getByRole('button').first().click();
	await expect(page.locator('[data-field="title"] input[name="field_title_selector"]')).toHaveValue(
		'h2 a'
	);
	await expect(page.locator('[data-field="title"]')).toContainText('12/12');
	expect(reads).toBe(1);
});

test('editing the address stops the proof instead of answering about another page', async ({
	page
}) => {
	await page.goto('/recipes');
	await expect(page.getByText('12 stories on this page')).toBeVisible();

	await page.locator('input[name="url"]').fill('https://elsewhere.example/list');
	// The picker asks the open page; with a new address there is nothing to ask.
	await page.locator('input[name="items"]').fill('article');
	await expect(page.getByText('The address changed.')).toBeVisible();
});

test('a selector that reads nothing says so instead of going blank', async ({ page }) => {
	await page.goto('/recipes');
	await expect(page.getByText('12 stories on this page')).toBeVisible();

	const items = page.locator('input[name="items"]');
	await items.fill('div.nothing');
	await expect(page.getByText('No stories matched.')).toBeVisible();
	// The address and the recipe are still there: a wrong selector is a step, not
	// a lost draft.
	await expect(page.locator('input[name="url"]')).toHaveValue('https://example.com/news');
});
