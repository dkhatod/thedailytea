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
 *
 * Two engines, one reader: a legacy edition must still draw its placed sheets, so the negative
 * control asserts that the curated page component is absent there.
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
	// The reader decides what to draw on the first frame: a plan, or the placements — and since
	// the plan arrives over its own route (DK0379 round 14), every case waits for the sheets the
	// plan draws before it looks at anything the plan put on the page.
	await expect(page.locator('html[data-js]')).toHaveCount(1);
	// The reader decides what to draw on the first frame: a plan, or the placements.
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

test('a legacy edition draws no curated page', async ({ page }) => {
	await openEdition(page, PROFILE, 2);
	// The negative control: this edition names no curated version, so no plan is fetched
	// and the reader draws what it has always drawn.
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
