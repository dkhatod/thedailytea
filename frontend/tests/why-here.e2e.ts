import { expect, test, type Page } from '@playwright/test';

/**
 * "Why here?" in a real browser (TASK-DK0095).
 *
 * The popover is a native `popover`, so this test proves the path a render test
 * cannot: Enter opens it from the keyboard, Escape closes it, and the button
 * reports its own state while it is open.
 */

const EDITION = '/papers/placed/editions/45';

async function openArticle(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
}

test('why here: opens from the keyboard, answers, and Escape closes it', async ({
	page,
	baseURL
}) => {
	await openArticle(page, baseURL);

	const trigger = page.locator('.article-surface').getByRole('button', { name: /^Why is / });
	await expect(trigger).toHaveCount(1);
	await trigger.focus();
	await expect(trigger).toBeFocused();

	await page.keyboard.press('Enter');
	const panel = page.locator('.article-surface .why-panel');
	await expect(panel).toBeVisible();
	await expect(trigger).toHaveAttribute('aria-expanded', 'true');

	// The three facts, in a reader's words: the source, the deciding reason, and
	// no bare reason code anywhere.
	await expect(panel.locator('[data-why="source"]')).toContainText('From');
	await expect(panel.locator('[data-why="deciding"]')).not.toBeEmpty();
	await expect(panel).not.toContainText('matched_feed');
	await expect(panel).not.toContainText('within_window');

	await page.keyboard.press('Escape');
	await expect(panel).toBeHidden();
	await expect(trigger).toHaveAttribute('aria-expanded', 'false');
});

test('why here: the close button returns the reader to the story', async ({ page, baseURL }) => {
	await openArticle(page, baseURL);
	const trigger = page.locator('.article-surface').getByRole('button', { name: /^Why is / });
	await trigger.click();
	const panel = page.locator('.article-surface .why-panel');
	await expect(panel).toBeVisible();
	await panel.getByRole('button', { name: 'Close' }).click();
	await expect(panel).toBeHidden();
	// The story it explains is still on screen; the popover never navigates.
	await expect(page.locator('.article-surface h1')).toBeVisible();
});

test('why here: it is not printed', async ({ page, baseURL }) => {
	await openArticle(page, baseURL);
	// A reading aid is never part of the paper, on screen or on paper.
	await expect(page.locator('.article-surface .why-trigger')).toHaveCount(1);
	const hidden = await page
		.locator('.article-surface .why-here')
		.evaluate((node) => getComputedStyle(node).display);
	expect(hidden).not.toBe('none');
	await page.emulateMedia({ media: 'print' });
	const printed = await page
		.locator('.article-surface .why-here')
		.evaluate((node) => getComputedStyle(node).display);
	expect(printed).toBe('none');
});
