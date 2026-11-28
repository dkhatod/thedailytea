import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

/**
 * An open is an outcome (ADR-0096 §3c).
 *
 * §7.3 makes "which featured items the reader opened" the measure later work is checked against,
 * and until this ships `item_reads` has no writer. So this case drives the production path: a
 * title opened in the reader posts to `/api/editions/{id}/reads`, SvelteKit forwards it as the
 * signed-in reader, and the stand-in API records it. The assertion is the recorded pair of ids,
 * not a rendered word: nothing about this feature is visible to the reader.
 *
 * Counting is per page, because the stand-in is shared by the whole suite in parallel.
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
const CURATED_ID = '10000000-0000-4000-8000-000000000003';
const API = FAKE_API;

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

/** The edition page, once the reader has mounted and drawn its sheets. */
async function openEdition(page: Page) {
	await page.goto(`/papers/${PROFILE}/editions/3`, { waitUntil: 'domcontentloaded' });
	await expect(page.locator('html[data-js]')).toHaveCount(1);
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
	await page.waitForLoadState('networkidle');
}

/** Every `POST .../reads` this page sent, in order. */
function recordPosts(page: Page): Record<string, unknown>[] {
	const posted: Record<string, unknown>[] = [];
	page.on('request', (request) => {
		if (request.method() === 'POST' && new URL(request.url()).pathname.endsWith('/reads')) {
			posted.push(request.postDataJSON() as Record<string, unknown>);
		}
	});
	return posted;
}

test('opening an article from the paper records exactly one open, once', async ({ page }) => {
	const posted = recordPosts(page);
	await openEdition(page);
	// A paper that is only read is not opened: nothing is posted before a title is chosen.
	expect(posted).toHaveLength(0);

	const heading = page.locator('.curated-page h3[data-item], .curated-page h2[data-item]').first();
	await heading.click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect.poll(() => posted.length).toBe(1);

	// The reader posted the item it opened: an id, which is all the record holds. The fixture plan
	// names its items with mockup ids, so the id is asserted for presence and for arriving at the
	// API; the uuid the real API requires is its own contract, proved in its own tests.
	const itemId = posted[0].item_id as string;
	expect(itemId).not.toBe('');

	// And the call reached the API: the route forwarded it rather than answering locally.
	await expect
		.poll(async () => {
			const held = (await (await fetch(`${API}/__reads`)).json()) as {
				reads: { edition_id: string; item_id: string }[];
			};
			return held.reads.filter((read) => read.edition_id === CURATED_ID && read.item_id === itemId);
		})
		.toHaveLength(1);
});
