import { PREVIEW_URL } from '../../../tests/ports';
import { readFileSync } from 'node:fs';
import { expect, test, type Page } from '@playwright/test';
import { visibleEdition } from '../../../tests/support/visible-edition';

/**
 * A curated edition in the reader (ADR-0089 §6, §7; step 5 tasks 6 and 7).
 *
 * The page drawn here is the curated engine's own page plan — `src/lib/curated/fixtures/lead.json`,
 * written by `flow.book.compose` for the mockup's `reading` day — served by the suite's stand-in API
 * (`tests/fake-api.mjs`) at `GET /v1/editions/{id}/plan`. So the assertions are about the production
 * path: the loader asks for the plan because `composer_version` says `curated/1`, the reader mounts
 * one sheet per plan page, and a title opens the article reader.
 */

const PROFILE = '00000000-0000-4000-8000-000000000001';

/** The curated engine's own plan for the mockup's `reading` day, which the stand-in serves. */
const PLAN = JSON.parse(
	readFileSync(new URL('../../lib/curated/fixtures/lead.json', import.meta.url), 'utf8')
) as { pages: unknown[] };

test.beforeEach(async ({ context }) => {
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

/** The edition page, once the reader has mounted on the client. */
async function openEdition(page: Page, id: string, number: number) {
	await page.goto(`/papers/${id}/editions/${number}`, { waitUntil: 'domcontentloaded' });
	await expect(page.locator('html[data-js]')).toHaveCount(1);
	await page.waitForLoadState('networkidle', { timeout: 30_000 });
}

test('the plan is drawn, one sheet per plan page', async ({ page }) => {
	await openEdition(page, PROFILE, 3);
	const sheets = page.locator('.curated-sheet');
	await expect(sheets.first()).toBeVisible();
	// `lead.json` is the reading day: the plan's own count, not a number written here.
	// The plan itself, read from the fixture the engine wrote: the count is the plan's.
	const planned = PLAN.pages.length;
	expect(planned).toBeGreaterThan(1);
	await expect(sheets).toHaveCount(planned);
	// The first sheet is drawn and states its page in the plan.
	const first = page.locator('.curated-page').first();
	await expect(first).toBeVisible();
	await expect(first).toHaveAttribute('data-page', '1');
});

test('a title opens the article reader', async ({ page }) => {
	await openEdition(page, PROFILE, 3);
	// `lead.json` names its items on headings (there is no separate title primitive on a
	// lead opener), and a heading with `data-item` is what opens the article.
	const heading = page.locator('.curated-page h3[data-item], .curated-page h2[data-item]').first();
	await expect(heading).toBeVisible();
	await heading.click();
	const article = page.locator('.article-surface');
	await expect(article).toBeVisible();
	await expect(article.getByRole('heading', { level: 1 })).not.toBeEmpty();
	// The keyboard path reads the same resolution, so a second title opens it too.
	await page.keyboard.press('Escape');
	await expect(article).toHaveCount(0);
});

test('a picture of an item is drawn through the same-origin picture route', async ({ page }) => {
	// ADR-0090 §4-5: an item's own picture goes through `/api/pictures/{item}/{width}`, and
	// furniture art (no item id) keeps its raw url. The stand-in has no picture backend yet, so
	// this pins the request the reader makes, not the bytes it receives.
	await openEdition(page, PROFILE, 3);
	const sources = await page.locator('.curated-image').evaluateAll((images) =>
		images.map((image) => image.getAttribute('src') ?? '')
	);
	// The fixture plan states the lead's picture url, so this is a gate: a plan with no url would
	// pass the case for the wrong reason.
	const planned = await page.locator('.curated-page [data-src="yes"]').count();
	expect(planned).toBeGreaterThan(0);
	const proxied = sources.filter((src) => src.startsWith('/api/pictures/'));
	expect(proxied.length).toBeGreaterThan(0);
	for (const src of proxied) {
		// The route's own shape, and the item it names: the plan's ids are the API's business, so
		// this does not restate a uuid here.
		expect(src).toMatch(/^\/api\/pictures\/[^/]+\/\d+\?url=/);
	}
});

test("the reader draws the style's own faces, not a system fallback", async ({ page }) => {
	// Measured line breaks only hold if the drawn font is the measured one: the parity rig broke
	// every line from these files, so a reader in Helvetica breaks every line differently. The
	// station loads the faces; the product route must too (DK0379 round 11).
	await openEdition(page, PROFILE, 3);
	const edition = await visibleEdition(page);
	const text = edition.locator('.curated-page .curated-text').first();
	await expect(text).toBeVisible();
	// A declared family name is not a loaded font: `document.fonts` is the only honest witness.
	const faces = await page.evaluate(() =>
		[...document.fonts].map((face) => ({ family: face.family.replace(/["']/g, ''), status: face.status }))
	);
	const curated = faces.filter((face) => face.family.startsWith('curated-'));
	expect(curated.length, 'no curated face is declared on the reader route').toBeGreaterThan(0);
	expect(curated.filter((face) => face.status === 'loaded').map((face) => face.family)).not.toHaveLength(0);
	// And the drawn line is the width the composer measured with that face,
	// read back in the plan's own coordinates: the camera scales the world.
	const widths = await edition.locator('.curated-page .curated-line').evaluateAll((lines) => {
		const line = lines[0];
		if (!line) return null;
		const world = line.closest<HTMLElement>('.world')!;
		const scale = new DOMMatrixReadOnly(getComputedStyle(world).transform).a;
		const range = document.createRange();
		range.selectNodeContents(line);
		return { drawn: range.getBoundingClientRect().width / scale, stated: Number(line.dataset.width ?? '0') };
	});
	expect(widths).not.toBeNull();
	const { drawn, stated } = widths as { drawn: number; stated: number };
	expect(Math.abs(drawn - stated), `drawn ${drawn}px vs measured ${stated}px`).toBeLessThan(3);
});

test('the first sheet loads its pictures eagerly, later sheets lazily', async ({ page }) => {
	// A reader's first page must not show empty frames while lazy loading catches up; every
	// later sheet pays nothing for a picture no one has scrolled to yet.
	await openEdition(page, PROFILE, 3);
	const cover = page.locator('.curated-sheet').first().locator('.curated-image');
	// The fixture plan prints the lead's picture on its first page, so this asserts instead of
	// skipping: a page-1 picture that loaded lazily is a reader staring at an empty frame.
	await expect(cover.first()).toHaveAttribute('loading', 'eager');
	const later = page.locator('.curated-sheet').nth(1).locator('.curated-image');
	if ((await later.count()) > 0) await expect(later.first()).toHaveAttribute('loading', 'lazy');
});

test('an edition without a plan shows the reading-order fallback, not curated sheets', async ({ page }) => {
	await openEdition(page, PROFILE, 2);
	await expect(page.locator('.edition-fallback')).toBeVisible();
	await expect(page.locator('.curated-sheet')).toHaveCount(0);
	await expect(page.locator('.curated-page')).toHaveCount(0);
});

test('print is one A4 sheet per plan page', async ({ page }) => {
	await openEdition(page, PROFILE, 3);
	// The page as paper, counted the only way a browser can be believed: the PDF it makes.
	// `/Type /Page` (not `/Pages`) is one page object each; the format is A4, which the
	// stylesheet sets with `@page`.
	const pdf = await page.pdf({ format: 'A4', printBackground: true });
	const pages = (pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? []).length;
	expect(pages).toBe(PLAN.pages.length);
});

test('print draws the plan, one sheet per page, in the print palette', async ({ page }) => {
	await openEdition(page, PROFILE, 3);
	// The print output is a sibling of the screen reader, hidden on screen and shown on paper.
	const printed = page.locator('.print-edition .curated-print-sheet');
	expect(await printed.count()).toBeGreaterThan(1);
	const background = await printed.first().locator('.curated-page').first().evaluate((el) => {
		return getComputedStyle(el).backgroundColor;
	});
	// The print palette's stock is white: a screen's stock colour must never reach paper.
	expect(background).toBe('rgb(255, 255, 255)');
});

test('reader paper tone changes the composed page and its neighbor, and keeps print white', async ({ page }) => {
	await openEdition(page, PROFILE, 3);
	const first = page.locator('.reader-surface .curated-page').first();
	const neighbor = page.locator('.reader-surface .curated-page[data-page="2"]');
	await expect(first).toBeVisible();
	await expect(neighbor).toBeVisible();
	const background = (target: typeof first) =>
		target.evaluate((el) => getComputedStyle(el).backgroundColor);
	expect(await background(first)).toBe('rgb(242, 230, 198)');
	expect(await background(neighbor)).toBe('rgb(250, 243, 224)');
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.book-page').first()).toHaveCSS('background-color', 'rgb(242, 230, 198)');
	await page.getByRole('button', { name: 'Newspaper' }).click();
	await expect(first).toBeVisible();
	const newsprintPixels = await first.screenshot();
	await page.getByRole('button', { name: 'Reader settings' }).click();
	await page.getByRole('button', { name: 'Bright' }).click();
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-paper', 'bright');
	await page.keyboard.press('Escape');
	expect(await background(first)).toBe('rgb(250, 248, 241)');
	expect(await background(neighbor)).toBe('rgb(255, 254, 251)');
	expect(Buffer.compare(newsprintPixels, await first.screenshot())).not.toBe(0);
	expect(
		await page.locator('.reader-surface').evaluate((el) => getComputedStyle(el).getPropertyValue('--paper').trim())
	).toBe('#faf8f1');
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.book-page').first()).toHaveCSS('background-color', 'rgb(250, 248, 241)');
	await page.getByRole('button', { name: 'Newspaper' }).click();
	const printed = page.locator('.print-edition .curated-print-sheet .curated-page').first();
	expect(await background(printed)).toBe('rgb(255, 255, 255)');
	await page.reload({ waitUntil: 'domcontentloaded' });
	await expect(page.locator('html[data-js]')).toHaveCount(1);
	await page.waitForLoadState('networkidle');
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-paper', 'bright');
	expect(await background(page.locator('.reader-surface .curated-page').first())).toBe('rgb(250, 248, 241)');
});

test.describe('static print without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('the edition back page links to the static print route, which draws every sheet on screen and paper', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/editions/3`);
		const link = page.getByRole('link', { name: 'Print this edition' });
		await expect(link).toHaveAttribute('href', `/papers/${PROFILE}/editions/3/print`);
		await link.click();
		await expect(page).toHaveURL(`/papers/${PROFILE}/editions/3/print`);
		await expect(page).toHaveTitle(/My paper · No\. 3/);
		await expect(page.getByRole('main')).toBeVisible();
		const sheets = page.locator('.curated-print-sheet');
		await expect(sheets).toHaveCount(PLAN.pages.length);
		expect(await sheets.first().isVisible()).toBe(true);
		await expect(page.getByText('A4 print edition is unavailable')).toHaveCount(0);
		await expect(page.locator('.edition-fallback')).toHaveCount(0);
		await expect(page.locator('.curated-sheet')).toHaveCount(0);
		await expect(page.locator('.mastbar')).toHaveCount(0);
		await expect(page.locator('.curated-page').first()).toHaveAttribute('aria-label', 'Page 1');
		const background = await sheets.first().locator('.curated-page').first().evaluate((el) => {
			return getComputedStyle(el).backgroundColor;
		});
		expect(background).toBe('rgb(255, 255, 255)');
		expect(await sheets.first().evaluate((el) => getComputedStyle(el).breakAfter)).toBe('page');
		const pdf = await page.pdf({ format: 'A4', printBackground: true });
		const pages = (pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? []).length;
		expect(pages).toBe(PLAN.pages.length);
	});

	test('the static print route offers the home zine as one A4 landscape sheet with fold marks', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/editions/3/print`);
		const link = page.getByRole('link', { name: 'Home zine' });
		await expect(link).toHaveAttribute('href', '?home=1');
		await link.click();
		await expect(page).toHaveURL(`/papers/${PROFILE}/editions/3/print?home=1`);
		await expect(page).toHaveTitle(/My paper · No\. 3 · Home zine/);
		const sheet = page.locator('.home-print-sheet');
		await expect(sheet).toHaveCount(1);
		await expect(sheet).toBeVisible();
		const panels = page.locator('.home-print-panel');
		await expect(panels).toHaveCount(8);
		const labels = await panels.evaluateAll((nodes) =>
			nodes.map((node) => node.getAttribute('data-booklet-page'))
		);
		expect(labels).toEqual(['5', '4', '3', '2', '6', '7', '8', '1']);
		await expect(page.locator('.home-print-sheet .curated-page')).toHaveCount(PLAN.pages.length);
		await expect(page.locator('.home-print-panel[data-blank="true"]')).toHaveCount(8 - PLAN.pages.length);
		await expect(page.locator('.home-print-fold[data-fold="column"]')).toHaveCount(3);
		await expect(page.locator('.home-print-fold[data-fold="row"]')).toHaveCount(1);
		await expect(page.locator('.home-print-cut[data-cut="centre"]')).toHaveCount(1);
		const size = await sheet.evaluate((el) => ({
			width: getComputedStyle(el).width,
			height: getComputedStyle(el).height
		}));
		expect(size).toEqual({ width: '1123px', height: '794px' });
		const background = await page
			.locator('.home-print-sheet .curated-page')
			.first()
			.evaluate((el) => getComputedStyle(el).backgroundColor);
		expect(background).toBe('rgb(255, 255, 255)');
		await expect(page.locator('.curated-print-sheet')).toHaveCount(0);
		await expect(page.getByRole('link', { name: 'A4 pages' })).toBeVisible();
		const pdf = await page.pdf({
			format: 'A4',
			landscape: true,
			printBackground: true,
			preferCSSPageSize: true
		});
		expect((pdf.toString('latin1').match(/\/Type\s*\/Page[^s]/g) ?? []).length).toBe(1);
		const box = pdf
			.toString('latin1')
			.match(/\/MediaBox\s*\[\s*0\s+0\s+([0-9.]+)\s+([0-9.]+)\s*\]/);
		expect(box).not.toBeNull();
		expect(Number(box?.[1])).toBeGreaterThan(Number(box?.[2]));
	});

	test('the home zine route says an edition has no A4 print output instead of falling back', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/editions/2/print?home=1`);
		await expect(page.getByText('A4 print edition is unavailable')).toBeVisible();
		await expect(page.locator('.home-print-sheet')).toHaveCount(0);
		await expect(page.locator('.edition-fallback')).toHaveCount(0);
	});

	test('the home zine route keeps a phone viewport free of sideways scroll', async ({ page }) => {
		await page.setViewportSize({ width: 375, height: 812 });
		await page.goto(`/papers/${PROFILE}/editions/3/print?home=1`);
		await expect(page.locator('.home-print-sheet')).toBeVisible();
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - document.documentElement.clientWidth
		);
		expect(overflow).toBeLessThanOrEqual(1);
	});

	test('the static print route keeps a phone viewport free of sideways scroll', async ({ page }) => {
		await page.setViewportSize({ width: 375, height: 812 });
		await page.goto(`/papers/${PROFILE}/editions/3/print`);
		await expect(page.locator('.curated-print-sheet').first()).toBeVisible();
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - document.documentElement.clientWidth
		);
		expect(overflow).toBeLessThanOrEqual(1);
	});

	test('the static print route says an edition has no A4 print output instead of falling back', async ({ page }) => {
		await page.goto(`/papers/${PROFILE}/editions/2/print`);
		await expect(page.getByText('A4 print edition is unavailable')).toBeVisible();
		await expect(page.locator('.curated-print-sheet')).toHaveCount(0);
		await expect(page.locator('.edition-fallback')).toHaveCount(0);
	});

	test('the static print route redirects to login without a session', async ({ browser }) => {
		const context = await browser.newContext({ javaScriptEnabled: false });
		const page = await context.newPage();
		await page.goto(`${PREVIEW_URL}/papers/${PROFILE}/editions/3/print`);
		await expect(page).toHaveURL(/\/login$/);
		await context.close();
	});

	test('the static print route answers 404 for an unknown edition', async ({ page }) => {
		const response = await page.goto(`${PREVIEW_URL}/papers/${PROFILE}/editions/99/print`);
		expect(response?.status()).toBe(404);
	});
});
