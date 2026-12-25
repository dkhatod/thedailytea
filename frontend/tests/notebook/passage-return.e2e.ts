import { expect, test, type Page } from '@playwright/test';
import { FAKE_API, resetFakeApi, session, sessionFor, useSession } from './support';

const PASSAGE_PROFILE = '00000000-0000-4000-8000-00000000000c';
const PASSAGE_OLD = '66666666-6666-4666-8666-666666666666';
const PASSAGE_NEW = '77777777-7777-4777-8777-777777777777';
const PASSAGE_EDITION = `/papers/${PASSAGE_PROFILE}/editions/1`;
const OLD_BODY0 = 'The harbour board met on Tuesday. The harbour board met again.';
const OLD_BODY2 = 'A note \u{1f642} follows the tide.';

test.beforeEach(async ({ request }, testInfo) => {
	useSession(sessionFor(testInfo.file));
	await resetFakeApi(request);
});

async function signIn(page: Page, baseURL: string | undefined) {
	await page.context().addCookies([{ name: 'tdt_session', value: session(), url: baseURL! }]);
}

function watchVersions(page: Page): string[] {
	const seen: string[] = [];
	page.on('request', (request) => {
		const url = request.url();
		if (/\/api\/item-versions\//.test(url) || /\/latest-version$/.test(url)) seen.push(url);
	});
	return seen;
}

async function openPassageArticle(page: Page, baseURL: string | undefined) {
	await signIn(page, baseURL);
	await page.goto(PASSAGE_EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.curated-sheet .curated-page [data-article-control="passage-article"]').first()).toBeVisible();
	await page.locator('.curated-sheet .curated-page [data-article-control="passage-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect(page.locator('.article-surface [data-block-index="0"]')).toContainText('The harbour board met on Tuesday.');
}

async function selectExact(page: Page, blockIndex: number, source: string, quote: string) {
	const startOffset = source.indexOf(quote);
	expect(startOffset).toBeGreaterThanOrEqual(0);
	await page.locator(`.article-surface [data-block-index="${blockIndex}"]`).evaluate((element, range) => {
		const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
		let cursor = 0;
		let startNode: Text | null = null;
		let startIn = 0;
		let endNode: Text | null = null;
		let endIn = 0;
		while (walker.nextNode()) {
			const node = walker.currentNode as Text;
			const length = node.textContent?.length ?? 0;
			if (!startNode && range.start >= cursor && range.start <= cursor + length) {
				startNode = node;
				startIn = range.start - cursor;
			}
			if (!endNode && range.end >= cursor && range.end <= cursor + length) {
				endNode = node;
				endIn = range.end - cursor;
			}
			cursor += length;
		}
		if (!startNode || !endNode) throw new Error('selection text not found');
		const selection = window.getSelection()!;
		const blockRange = document.createRange();
		blockRange.setStart(startNode, startIn);
		blockRange.setEnd(endNode, endIn);
		selection.removeAllRanges();
		selection.addRange(blockRange);
		document.dispatchEvent(new Event('selectionchange'));
	}, { start: startOffset, end: startOffset + quote.length });
}

async function highlightSelection(page: Page) {
	const menu = page.getByRole('toolbar', { name: 'Selected passage' });
	await expect(menu).toBeVisible();
	await menu.getByRole('button', { name: 'Highlight Amber' }).click();
}

test('returns from Notebook on a phone to the printed passage in another frame', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1200, height: 900 });
	const versions = watchVersions(page);
	await openPassageArticle(page, baseURL);
	await selectExact(page, 0, OLD_BODY0, 'harbour board');
	await highlightSelection(page);
	await expect(page.locator('.article-surface [data-block-index="0"] mark')).toHaveText('harbour board');
	await page.locator('.article-bar').getByRole('link', { name: 'Notebook' }).click();
	await expect(page).toHaveURL(/\/notes/);
	await page.setViewportSize({ width: 390, height: 844 });
	await page.reload({ waitUntil: 'networkidle' });
	const started = Date.now();
	await page.getByRole('link', { name: 'Return to article' }).click();
	await expect(page.locator('.printed-passage')).toBeVisible();
	const elapsed = Date.now() - started;
	test.info().annotations.push({ type: 'time-to-passage-ms', description: String(elapsed) });
	console.log(`time-to-passage-ms=${elapsed}`);
	expect(elapsed).toBeLessThan(5000);
	await expect(page.locator('.article-surface')).toHaveCount(0);
	await expect(page.locator('.curated-page[data-frame="phone-2"] .printed-passage')).toHaveText('harbour board');
	await expect(page.locator('.curated-page[data-frame="a4-2"] .printed-passage')).toHaveCount(0);
	await expect.poll(() => page.evaluate(() => document.activeElement?.classList.contains('printed-passage') ?? false)).toBe(true);
	const box = await page.locator('.printed-passage').boundingBox();
	expect(box).not.toBeNull();
	expect(box!.width).toBeGreaterThan(0);
	expect(box!.height).toBeGreaterThan(0);
	expect(box!.x).toBeGreaterThanOrEqual(0);
	expect(box!.y).toBeGreaterThanOrEqual(0);
	expect(box!.x + box!.width).toBeLessThanOrEqual(390);
	expect(versions.some((url) => url.includes(PASSAGE_OLD))).toBe(true);
	expect(versions.some((url) => url.includes(PASSAGE_NEW))).toBe(false);
	expect(versions.some((url) => url.includes('latest-version'))).toBe(false);
});

test('a drop-cap opening passage returns the exact printed range including the initial', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1200, height: 900 });
	await openPassageArticle(page, baseURL);
	await selectExact(page, 0, OLD_BODY0, 'The harbour board met on Tuesday.');
	await highlightSelection(page);
	await page.locator('.article-bar').getByRole('link', { name: 'Notebook' }).click();
	await expect(page).toHaveURL(/\/notes/);
	await page.setViewportSize({ width: 390, height: 844 });
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('link', { name: 'Return to article' }).click();
	await expect(page.locator('.printed-passage').first()).toBeVisible();
	await expect(page.locator('.article-surface')).toHaveCount(0);
	await expect(page.locator('.curated-page[data-frame="phone-2"] .printed-passage')).toHaveText(['T', 'he harbour board met', 'on Tuesday.']);
	await expect(page.locator('.curated-page[data-frame="phone-2"] .curated-cap .printed-passage')).toHaveText('T');
	await expect.poll(() => page.evaluate(() => document.activeElement?.classList.contains('printed-passage') ?? false)).toBe(true);
});

test('an omitted frame and list text return to the exact article with an explicit unavailable location', async ({ page, baseURL, request }) => {
	const headers = { cookie: `tdt_session=${session()}`, 'content-type': 'application/json' };
	const note = await (await request.post(`${FAKE_API}/v1/notes`, { headers, data: { title: 'Kept list story', body: 'My note.' } })).json();
	const created = await (await request.post(`${FAKE_API}/v1/highlights`, {
		headers,
		data: { item_version_id: PASSAGE_OLD, block_index: 1, start_offset: 10, end_offset: 16, quote: 'Second', colour: 'amber', note: 'List comment' }
	})).json();
	await request.put(`${FAKE_API}/v1/notes/${note.id}/marks/${created.id}`, { headers });
	await page.setViewportSize({ width: 390, height: 844 });
	const versions = watchVersions(page);
	await signIn(page, baseURL);
	await page.goto('/notes', { waitUntil: 'networkidle' });
	await page.evaluate((context) => sessionStorage.setItem('tdt-reading-context', JSON.stringify(context)), {
		path: PASSAGE_EDITION,
		itemId: 'passage-article',
		versionId: PASSAGE_OLD
	});
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Reference margin', exact: true }).click();
	await page.getByRole('button', { name: 'Read passage from Passage return story' }).click();
	await expect(page.getByRole('region', { name: 'Article reader' })).toBeVisible();
	await page.getByRole('link', { name: 'Return to article' }).click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect(page.locator('.return-notice')).toContainText("printed location isn't available");
	await expect(page.locator('.printed-passage')).toHaveCount(0);
	const list = page.locator('.article-surface [data-block-index="1"]');
	await expect(list.locator('mark')).toHaveText('Second');
	await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute('data-block-index') ?? null)).toBe('1');
	await expect(page.locator('.article-surface')).toContainText('First stepSecond step');
	expect(versions.some((url) => url.includes(PASSAGE_NEW))).toBe(false);
	expect(versions.some((url) => url.includes('latest-version'))).toBe(false);
});

test('a non-BMP character the print substituted returns to the exact article, not a guessed page', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1200, height: 900 });
	const versions = watchVersions(page);
	await openPassageArticle(page, baseURL);
	await expect(page.locator('.article-surface [data-block-index="2"]')).toContainText(OLD_BODY2);
	await selectExact(page, 2, OLD_BODY2, 'follows the');
	await highlightSelection(page);
	await page.locator('.article-bar').getByRole('link', { name: 'Notebook' }).click();
	await expect(page).toHaveURL(/\/notes/);
	await page.reload({ waitUntil: 'networkidle' });
	await page.getByRole('link', { name: 'Return to article' }).click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect(page.locator('.return-notice')).toContainText("printed location isn't available");
	await expect(page.locator('.printed-passage')).toHaveCount(0);
	const block = page.locator('.article-surface [data-block-index="2"]');
	await expect(block.locator('mark')).toHaveText('follows the');
	await expect(block).toContainText(OLD_BODY2);
	await expect(page.locator('.article-surface')).not.toContainText('Corrected wording after the meeting.');
	await expect.poll(() => page.evaluate(() => document.activeElement?.getAttribute('data-block-index') ?? null)).toBe('2');
	expect(versions.some((url) => url.includes(PASSAGE_NEW))).toBe(false);
	expect(versions.some((url) => url.includes('latest-version'))).toBe(false);
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('the edition keeps its static reading-order fallback', async ({ page, baseURL }) => {
		await signIn(page, baseURL);
		await page.goto(`${PASSAGE_EDITION}?resumeReading=1`, { waitUntil: 'domcontentloaded' });
		await expect(page.locator('.edition-fallback')).toBeVisible();
		await expect(page.locator('.edition-fallback')).toContainText('Passage return story');
		await expect(page.locator('.reader-bar')).toHaveCount(0);
	});
});
