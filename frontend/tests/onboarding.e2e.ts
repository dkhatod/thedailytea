import { expect, test } from '@playwright/test';

/**
 * The first-paper reveal (TASK-DK0081): after onboarding, the preparing
 * scene pours while the edition composes, then lifts into the reader.
 *
 * The fake API answers the flow with job 1 (two `running` polls, then
 * `succeeded`), job 2 (`succeeded` at once) and job 3 (`failed`).
 */
const PROFILE = '00000000-0000-4000-8000-000000000001';
const READER = new RegExp(`/papers/${PROFILE}/editions/2`);

test.describe('first paper reveal', () => {
	test.beforeEach(async ({ context, request }) => {
		// Fresh job counter for this case: job 1 must still be `running`.
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: 'http://localhost:4173' }]);
		await request.post('http://localhost:4180/__reset');
	});

	test('pours while the edition composes, then lifts into the reader', async ({ context, page }) => {
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: 'http://localhost:4173' }]);

		// Start mid-flow: the job is running and the scene is up.
		await page.goto(`/onboarding?profile=${PROFILE}&job=1`);
		await expect(page.locator('.preparing-scene')).toBeVisible();
		await expect(page.locator('.status')).toContainText('Steeping');
		await expect(page.locator('.sheet')).toBeVisible();
		// The room follows the hour, the masthead the paper.
		await expect(page.locator('.lamp')).toBeVisible();
		await expect(page.locator('.mast-name')).toContainText('The Daily Tea');

		// The pour lands, the ready line holds, and the curtain lifts into
		// the reader while the scene is still on screen.
		await expect(page.locator('.done-line')).toHaveText('Your paper is ready.', { timeout: 20_000 });
		await page.waitForURL(READER, { timeout: 20_000 });
		await expect(page.locator('.preparing-scene')).toHaveClass(/lifting/, { timeout: 10_000 });
		// The lift finishes and the scene unmounts; the reader is free.
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
	});

	test('the ready page links to the reader without JavaScript', async ({ browser }) => {
		const context = await browser.newContext({ javaScriptEnabled: false });
		const page = await context.newPage();
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: 'http://localhost:4173' }]);

		// Job 2 is already done: the static ready page, no scene, a link.
		await page.goto(`/onboarding?profile=${PROFILE}&job=2`);
		await expect(page.getByRole('status')).toContainText('Your paper is ready.');
		await expect(page.locator('.preparing-scene')).toHaveCount(0);
		await page.getByRole('link', { name: 'Go to your paper' }).click();
		await page.waitForURL(READER, { timeout: 15_000 });
	});

	test('a failed job shows the retry page, not the scene', async ({ context, page }) => {
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: 'http://localhost:4173' }]);

		await page.goto(`/onboarding?profile=${PROFILE}&job=3`);
		await expect(page.locator('[role="alert"]')).toContainText('couldn’t finish');
		await expect(page.locator('.preparing-scene')).toHaveCount(0);
	});

	test('the whole journey: build the paper, watch the pour, land in the reader @smoke', async ({ context, page }) => {
		await context.addCookies([{ name: 'tdt_session', value: 'x', url: 'http://localhost:4173' }]);

		// The setup page offers its starter sources and one build button (the
		// source manager rewrote this step on main; the reveal below is this
		// branch's).
		await page.goto('/onboarding');
		await expect(page.getByText('a starter mix of Substacks already added')).toBeVisible();
		await page.getByRole('button', { name: 'Create my paper' }).click();

		// The build redirects mid-flow, so the scene comes up while the job runs.
		await expect(page.locator('.preparing-scene')).toBeVisible({ timeout: 15_000 });
		await expect(page.locator('.done-line')).toHaveText('Your paper is ready.', { timeout: 30_000 });
		await page.waitForURL(READER, { timeout: 30_000 });
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
	});
});
