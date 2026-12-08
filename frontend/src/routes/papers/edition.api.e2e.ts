import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { visibleEdition } from '../../../tests/support/visible-edition';

/**
 * The page reading a paper from the edition API, over HTTP, with no sample
 * data in the way. The API is `tests/fake-api.mjs`, which answers like the
 * real endpoints: a cursor-paginated list and a detail by edition id.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';

test.beforeEach(async ({ context }) => {
	await context.addCookies([
		{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }
	]);
});

test('renders the newest edition from the API', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	const edition = await visibleEdition(page);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('The Daily Tea');
	await expect(
		page.getByRole('heading', { level: 3, name: 'Second edition lead story' })
	).toBeVisible();
	await expect(page.getByRole('heading', { level: 2, name: 'Also today' })).toBeVisible();
	// The colophon says when it was composed, and that the time is UTC.
	await expect(edition.getByText('Updated 10:02 AM UTC')).toBeVisible();
});

test('names each story source from the edition snapshot', async ({ page }) => {	await page.goto(`/papers/${PROFILE}/editions/2`);
	// Scoped to each section: the back page's table lists the sources again.
	const front = page.getByRole('region', { name: 'Front Page' });
	const more = page.getByRole('region', { name: 'Also today' });
	// The front-page name also appears in a "why" line; assert on the byline credit.
	await expect(front.getByText('New River Dispatch · By')).toBeVisible();
	// The "why" line repeats the name with a prefix; exact match keeps the credit.
	await expect(more.getByText('The Long Margin', { exact: true })).toBeVisible();
});

test('finds an older edition on the second page of the list', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/1`);
	const edition = await visibleEdition(page);
	await expect(
		page.getByRole('heading', { level: 3, name: 'First edition lead story' })
	).toBeVisible();
	await expect(edition.getByText('Some sources were unavailable for this edition.')).toBeVisible();
});

test('links the neighbouring editions', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	await expect(page.getByRole('link', { name: /No\. 1 /i })).toHaveAttribute(
		'href',
		`/papers/${PROFILE}/editions/1`
	);
});

test('a stored story still zooms by fragment, without JavaScript', async ({ browser }) => {
	const context = await browser.newContext({ javaScriptEnabled: false });
	await context.addCookies([
		{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }
	]);
	const page = await context.newPage();
	await page.goto(`/papers/${PROFILE}/editions/2#story-front-0`);
	const edition = await visibleEdition(page);
	await expect(edition.locator('#story-front-0')).toBeVisible();
	await expect(page.getByRole('link', { name: '← Back to the page' })).toBeVisible();
	await context.close();
});

test('an edition number the paper does not have is a 404', async ({ page }) => {
	const response = await page.goto(`/papers/${PROFILE}/editions/7`);
	expect(response?.status()).toBe(404);
});

test('a paper that is not the caller\'s is a 404', async ({ page }) => {
	const response = await page.goto('/papers/11111111-1111-4111-8111-111111111111/editions/1');
	expect(response?.status()).toBe(404);
});

test('renders the reading fields and body blocks from the API', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	const edition = await visibleEdition(page);
	const lead = edition.locator('#story-front-0');
	await expect(lead.getByText('A one-line deck for the lead.')).toBeVisible();
	await expect(lead.getByText('By Jordan Pike')).toBeVisible();
	await expect(lead.getByText('The opening paragraph of the lead story.')).toBeVisible();
	await expect(lead.getByRole('heading', { level: 4, name: 'What happens next' })).toBeVisible();
	await expect(lead.getByRole('listitem').filter({ hasText: 'Second step' })).toBeVisible();
	await expect(lead.locator('blockquote')).toHaveText('A line worth quoting.');
	await expect(lead.locator('pre')).toHaveText('run --now');
});

test('drops an unknown block kind instead of rendering it', async ({ page }) => {
	await page.goto(`/papers/${PROFILE}/editions/2`);
	const edition = await visibleEdition(page);
	const lead = edition.locator('#story-front-0');
	await expect(lead).toBeVisible();
	// The lead plate is not asserted here. The packed edition layout elides a
	// plate that does not fit the remaining rows, and Linux resolves this font
	// stack to taller line boxes, so the same markup yields one image locally and
	// none in CI. Rendering a plate is covered by
	// EditionPage.render.test.ts, which lays out a single story on its own and
	// does not depend on how much room the packing left.
	await expect(lead.getByText('ignored')).toHaveCount(0);
});

test('the legacy edition URL opens the reader for that edition', async ({ page }) => {
	await page.goto('/edition/10000000-0000-4000-8000-000000000002');

	await expect(page).toHaveURL(`/papers/${PROFILE}/editions/2`);
	await expect(
		page.getByRole('heading', { level: 3, name: 'Second edition lead story' })
	).toBeVisible();
});

test('a malformed edition id is a 404', async ({ page }) => {
	const response = await page.goto('/edition/not-a-uuid');
	expect(response?.status()).toBe(404);
});
