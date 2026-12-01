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
	test.beforeEach(async ({ context, request }, testInfo) => {
		// The fake API keys job clocks by session; isolate each test and reset that session.
		const session = `onboarding-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
		await context.addCookies([{ name: 'tdt_session', value: session, url: 'http://localhost:4173' }]);
		const reset = await request.post('http://localhost:4180/__reset', {
			headers: { cookie: `tdt_session=${session}` }
		});
		expect(reset.ok()).toBe(true);
	});

	test('pours while the edition composes, then lifts into the reader', async ({ page }) => {

		// Start mid-flow: the job is running and the scene is up. The scene is in
		// the server HTML, so nothing else can paint in front of it.
		await page.goto(`/onboarding?profile=${PROFILE}&job=1`);
		await expect(page.locator('.preparing-scene')).toBeVisible();
		await expect(page.getByRole('progressbar')).toHaveCount(0);
		await expect(page.locator('.done-line')).toHaveText('Steeping your first paper');
		// The count is real and carries no invented percentage.
		await expect(page.locator('.status')).toContainText('Fetching');
		await expect(page.locator('.status')).not.toContainText('%');
		await expect(page.locator('.sheet')).toBeVisible();
		// The room follows the hour; the sheet's caption carries the paper.
		await expect(page.locator('.lamp')).toBeVisible();
		await expect(page.locator('.identity')).toContainText('The Daily Tea');

		// The pour lands, the ready line holds, and the curtain lifts into
		// the reader while the scene is still on screen.
		await expect(page.locator('.done-line')).toHaveText('Your paper is ready.', { timeout: 20_000 });
		await page.waitForURL(READER, { timeout: 20_000 });
		await expect(page.locator('.preparing-scene')).toHaveClass(/lifting/, { timeout: 10_000 });
		// The lift finishes and the scene unmounts; the reader is free.
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
	});

	test('the scene is server-rendered and links to the reader without JavaScript', async ({ browser, context: sessionContext }) => {
		const context = await browser.newContext({ javaScriptEnabled: false });
		const page = await context.newPage();
		await context.addCookies(await sessionContext.cookies());

		// No scripting at all: the pour is already painted, not hydrated into place.
		// Job 4 is a fresh counter, so it still answers `running` on this request.
		await page.goto(`/onboarding?profile=${PROFILE}&job=4`);
		await expect(page.locator('.preparing-scene')).toBeVisible();
		await expect(page.locator('.done-line')).toHaveText('Steeping your first paper');

		// Job 2 is already done: the same sheet lands and offers the way in.
		await page.goto(`/onboarding?profile=${PROFILE}&job=2`);
		await expect(page.getByRole('status')).toContainText('Opening your first edition');
		await page.getByRole('link', { name: 'Open your paper' }).click();
		await page.waitForURL(READER, { timeout: 15_000 });
	});

	test('a failed job shows the retry page, not the scene', async ({ page }) => {

		await page.goto(`/onboarding?profile=${PROFILE}&job=3`);
		await expect(page.locator('[role="alert"]')).toContainText('couldn’t finish');
		await expect(page.locator('.preparing-scene')).toHaveCount(0);
	});

	test('the whole journey: build the paper, watch the pour, land in the reader @smoke', async ({ page }) => {

		// Setup: the sources step, then delivery, then the review's build button
		// (issue 109). The reveal below is unchanged.
		await page.goto('/onboarding');
		await expect(page.locator('.mastbar')).toHaveCount(0);
		await expect(page.getByRole('heading', { name: 'Pick what goes in your paper' })).toBeVisible();
		await page.getByRole('link', { name: 'Continue' }).click();
		await page.getByRole('button', { name: 'Continue' }).click();
		await page.waitForURL(/step=review/);
		await page.getByRole('button', { name: 'Make my paper' }).click();

		// The build redirects mid-flow, so the scene comes up while the job runs.
		await expect(page.locator('.preparing-scene')).toBeVisible({ timeout: 15_000 });
		await expect(page.locator('.done-line')).toHaveText('Your paper is ready.', { timeout: 30_000 });
		await page.waitForURL(READER, { timeout: 30_000 });
		await expect(page.locator('.preparing-scene')).toHaveCount(0, { timeout: 10_000 });
		await expect(page.locator('.mastbar')).toHaveCount(0);
		await expect(page.locator('.reader-bar, nav[aria-label="Edition tools"]').first()).toBeVisible();
	});
});
