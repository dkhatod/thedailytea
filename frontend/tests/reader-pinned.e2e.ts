import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';

/**
 * Independent browser proof for the pinned article on the composed curated edition (DK0477).
 *
 * The fixture lives in `tests/fake-api.mjs` behind `tdt_session=e2e-pinned`: the SSR edition
 * detail is served with the plan's own item bodyless and bound to the older town version, while
 * the newer version keeps its different text. This file only uses the ordinary product route and
 * the real article control. The base session and the legacy edition are not touched here.
 *
 * Identity comes from the curated plan the engine actually prints, not from a second copy of an
 * id. The strings are the witness's two-version oracle; the unavailable copy is the Reader's own
 * notice. No assertion reads Reader state, render internals or a builder-authored unit test.
 */

const PROFILE = '00000000-0000-4000-8000-000000000001';
const PINNED_SESSION = 'e2e-pinned';
const OLD_VERSION = '11111111-1111-4111-8111-111111111111';
const NEW_VERSION = '22222222-2222-4222-8222-222222222222';
const OLD_BODY = 'The Town Council voted 5–2. Original saved wording.';
const NEW_BODY = 'Revised saved wording.';
const UNAVAILABLE = "This saved article isn't available right now.";

type Primitive = { role?: string; item_id?: string; lines?: { text?: string }[] };
const PLAN = JSON.parse(
	readFileSync(new URL('../src/lib/curated/fixtures/lead.json', import.meta.url), 'utf8')
) as { pages: { primitives: Primitive[] }[] };

// Identity comes from the named heading the reader will click, not from the first
// item-bearing line: a body line never renders a native article control.
const SHEET = 'P2';
const heading = PLAN.pages[1]?.primitives.find(
	(primitive) => primitive.role === 'heading' && primitive.item_id && primitive.lines?.length
);
const ITEM_ID = heading?.item_id;
const HEADING = heading?.lines?.map((line) => line.text ?? '').join(' ').trim();
if (!ITEM_ID || !HEADING) throw new Error('The second curated sheet has no printable heading to open.');

const control = (page: Page) =>
	page.locator(`[data-sheet="${SHEET}"] .curated-page [data-article-control="${ITEM_ID}"]`)
		.filter({ hasText: HEADING });

async function openEdition(page: Page, baseURL: string | undefined) {
	if (!baseURL) throw new Error('Playwright baseURL is required for the pinned session cookie.');
	await page.context().addCookies([
		{ name: 'tdt_session', value: PINNED_SESSION, url: baseURL }
	]);
	await page.goto(`/papers/${PROFILE}/editions/3`, { waitUntil: 'domcontentloaded' });
	await expect(page.locator('html[data-js]')).toHaveCount(1);
	await page.waitForLoadState('networkidle', { timeout: 30_000 });
	// Keep the default Single page. The visible page strip is the reader's own way
	// to make P2 active; no settings preload or hidden mode switch is used.
	await expect(page.locator('.reader-surface[data-mode="single"]')).toBeVisible();
	const tabs = page.getByRole('group', { name: 'Edition pages' });
	await expect(tabs.getByRole('button', { name: SHEET, exact: true })).toBeVisible();
	await tabs.getByRole('button', { name: SHEET, exact: true }).click();
	await expect(page.locator('.range')).toHaveText(SHEET);
	await expect(control(page)).toBeVisible();
}

/** Only the version routes are observed: which version was asked for, never how Reader works. */
function watchVersionRoutes(page: Page): string[] {
	const seen: string[] = [];
	page.on('request', (request) => {
		const url = request.url();
		if (/\/api\/item-versions\/[^/]+$/.test(url) || /\/api\/items\/[^/]+\/latest-version$/.test(url)) {
			seen.push(url);
		}
	});
	return seen;
}

function assertPinnedVersionOnly(requests: string[]) {
	expect(requests.some((url) => url.includes(`/api/item-versions/${OLD_VERSION}`))).toBe(true);
	expect(requests.some((url) => url.includes(NEW_VERSION))).toBe(false);
	expect(requests.some((url) => url.includes('/latest-version'))).toBe(false);
}

async function viewPosition(page: Page) {
	// A transition in flight would report a fraction of the movement, not the resting view.
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const box = await control(page).boundingBox();
	return { x: box?.x ?? 0, y: box?.y ?? 0, scroll: await page.evaluate(() => window.scrollY) };
}

async function openPinnedArticle(page: Page, baseURL: string | undefined) {
	const requests = watchVersionRoutes(page);
	await openEdition(page, baseURL);
	await control(page).scrollIntoViewIfNeeded();
	const before = await viewPosition(page);
	const sheet = await control(page).evaluate(
		(element) => element.closest('[data-sheet]')?.getAttribute('data-sheet') ?? ''
	);
	expect(sheet, 'the named control must belong to P2').toBe(SHEET);

	await control(page).click();
	const article = page.locator('.article-surface');
	await expect(article).toBeVisible();
	await expect(article.locator('[data-block-index]').first()).toContainText(OLD_BODY);
	await expect(article).not.toContainText(NEW_BODY);
	assertPinnedVersionOnly(requests);
	return { article, before, requests };
}

async function assertReturned(page: Page, before: { x: number; y: number; scroll: number }) {
	await expect(page.locator('.article-surface')).toHaveCount(0);
	await expect(control(page)).toBeFocused();
	await expect(page.locator(`[data-sheet="${SHEET}"]`)).toBeVisible();
	await expect.poll(async () => (await viewPosition(page)).scroll).toBe(before.scroll);
	const after = await viewPosition(page);
	expect(Math.abs(after.x - before.x), 'horizontal reading position changed').toBeLessThan(3);
	expect(Math.abs(after.y - before.y), 'vertical reading position changed').toBeLessThan(3);
}

for (const viewport of [
	{ width: 794, height: 1123 },
	{ width: 390, height: 844 }
]) {
	const label = `${viewport.width}×${viewport.height}`;

	test(`the curated control opens the saved article and Escape returns at ${label}`, async ({ page, baseURL }) => {
		await page.setViewportSize(viewport);
		const { article, before } = await openPinnedArticle(page, baseURL);
		await page.keyboard.press('Escape');
		await assertReturned(page, before);
		await expect(article).toHaveCount(0);
	});

	test(`the in-app Back control returns to the same article at ${label}`, async ({ page, baseURL }) => {
		await page.setViewportSize(viewport);
		const { article, before } = await openPinnedArticle(page, baseURL);
		const back = article.getByRole('button', { name: 'Return to the paper' });
		await expect(back).toBeEnabled();
		await back.click();
		await assertReturned(page, before);
	});

	test(`the state dialog owns focus from waiting to unavailable at ${label}`, async ({ page, baseURL }) => {
		await page.setViewportSize(viewport);
		let release!: () => void;
		const held = new Promise<void>((resolve) => { release = resolve; });
		await page.route(`**/api/item-versions/${OLD_VERSION}`, async (route) => {
			await held;
			await route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ code: 'not_found' }) });
		});
		await openEdition(page, baseURL);
		await control(page).click();

		const state = page.locator('.article-state');
		await expect(state).toContainText('Opening the saved article');
		await expect(state).toHaveAttribute('role', 'dialog');
		await expect(state).toHaveAttribute('aria-modal', 'true');
		await expect(state).toHaveAttribute('aria-label', /.+/);
		const back = state.getByRole('button', { name: 'Back to the paper' });
		await expect(back).toBeFocused();

		release();
		await expect(state).toContainText(UNAVAILABLE);
		await expect(back).toBeFocused();
		await expect(page.locator('.article-surface')).toHaveCount(0);
		await page.keyboard.press('Escape');
		await expect(state).toHaveCount(0);
		await expect(control(page)).toBeFocused();
	});

	test(`an unavailable pinned article says so and opens nothing newer at ${label}`, async ({ page, baseURL }) => {
		await page.setViewportSize(viewport);
		await page.route(`**/api/item-versions/${OLD_VERSION}`, (route) =>
			route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ code: 'not_found' }) })
		);
		const requests = watchVersionRoutes(page);
		await openEdition(page, baseURL);
		await control(page).click();

		const state = page.locator('.article-state');
		await expect(state).toContainText(UNAVAILABLE);
		await expect(state).not.toContainText(NEW_BODY);
		await expect(state).not.toContainText(OLD_BODY);
		await expect(page.locator('.article-surface')).toHaveCount(0);
		expect(requests.some((url) => url.includes(`/api/item-versions/${OLD_VERSION}`))).toBe(true);
		expect(requests.some((url) => url.includes(NEW_VERSION))).toBe(false);
		expect(requests.some((url) => url.includes('/latest-version'))).toBe(false);

		await state.getByRole('button', { name: 'Back to the paper' }).click();
		await expect(state).toHaveCount(0);
		await expect(control(page)).toBeFocused();
	});
}
