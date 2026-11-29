import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { visibleEdition } from '../../../tests/support/visible-edition';

/**
 * The edition page (issue #18). Docs: layout-and-rendering.md §4, §6, and the
 * Reader mockup notes. Sample editions are served by `lib/server/editions.ts`
 * by slug (`SAMPLE_EDITIONS=1`, set in playwright.config.ts) until the API
 * returns full article text.
 */

// The page redirects to /login without a session cookie.
test.beforeEach(async ({ context }) => {
	await context.addCookies([
		{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }
	]);
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('an edition is fully readable, in place @smoke', async ({ page }) => {
		await page.goto('/papers/demo/editions/42');
		const edition = await visibleEdition(page);
		await expect(page.getByRole('heading', { level: 1 })).toHaveText("flipersome's Daily Tea");
		for (const name of ['Front Page', 'Writing', 'Watch', 'Games & Manga', 'Style']) {
			await expect(page.getByRole('heading', { level: 2, name })).toBeVisible();
		}
		await expect(
			page.getByRole('heading', { level: 3, name: /Town approves Main Street bike corridor/ })
		).toBeVisible();
		// The full story text is on the page, not behind a link.
		await expect(edition.getByText('The Town Council voted 5–2 on Tuesday night')).toBeVisible();
		await expect(edition.getByText("That's everything in Monday's edition.")).toBeVisible();
	});

	test('a story zooms with only a URL fragment', async ({ page }) => {
		await page.goto('/papers/demo/editions/42#story-writing-1');
		const edition = await visibleEdition(page);
		const story = edition.locator('#story-writing-1');
		await expect(story).toBeVisible();
		await expect(story.getByRole('link', { name: '← Back to the page' })).toBeVisible();
		// Zoomed: the story fills the viewport.
		const box = await story.boundingBox();
		expect(box?.width).toBeGreaterThan(1000);
	});

	test('Finish issue and Regenerate are plain forms', async ({ page }) => {
		await page.goto('/papers/demo/editions/42');
		await expect(page.getByRole('button', { name: 'Finish issue' })).toBeVisible();
		await expect(page.getByRole('button', { name: 'Regenerate this edition' })).toBeVisible();
	});
});

test('stories do not link out', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	await expect(page.locator('article a[href^="http"]')).toHaveCount(0);
	await expect(page.getByText('Read the full story')).toHaveCount(0);
	await expect(page.getByText(/^Read (at|on) /)).toHaveCount(0);
});

test('has no "why" controls, Left out section or link to a newer edition', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	await expect(page.getByText('Why is this here')).toHaveCount(0);
	await expect(page.getByText('Left out')).toHaveCount(0);
	// No. 42 is the newest edition: nothing links forward. The "next scheduled
	// edition" line (TASK-U0003) is a different thing and may appear.
	await expect(page.locator('a[href="/papers/demo/editions/43"]')).toHaveCount(0);
});

test('clicking a story zooms it, and Escape closes it', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const edition = await visibleEdition(page);
	await edition.locator('#story-writing-0 .story-open').click();
	await expect(page).toHaveURL(/#story-writing-0$/);
	await expect(page.getByRole('link', { name: '← Back to the page' })).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page).toHaveURL(/#section-writing$/);
});

test('reports an unavailable source in its section', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const edition = await visibleEdition(page);
	await expect(edition.getByText("X/Twitter didn't respond this morning")).toBeVisible();
	await expect(edition.getByText('Last successful fetch: Sunday, 6:00 AM')).toBeVisible();
});

test('offers a skip link and links to the previous edition', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	await expect(page.getByRole('link', { name: "Skip to today's edition" })).toBeAttached();
	await expect(page.getByRole('link', { name: /No\. 41/ })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Print this edition' })).toBeVisible();
});

test('opens the past-editions sidebar without leaving the reader', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const edition = await visibleEdition(page);
	await edition.locator('summary', { hasText: 'Past editions' }).click();

	// The sidebar opens in place: the URL does not move to another page.
	await expect(page).toHaveURL('/papers/demo/editions/42');
	await expect(edition.getByRole('link', { name: /No\. 42/ })).toBeVisible();

	await edition.getByRole('link', { name: /No\. 42/ }).click();
	await expect(page.getByRole('heading', { level: 1 })).toHaveText("flipersome's Daily Tea");
});

test('the reader wordmark links to home', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	await page.getByRole('navigation', { name: 'Edition tools' }).getByRole('link', { name: 'The Daily Tea' }).click();
	await expect(page).toHaveURL('/home');
});

test('the edition reader has no site masthead and keeps notebook access', async ({ page }) => {
	await page.goto('/papers/quiet/editions/43');
	await expect(page.locator('.mastbar')).toHaveCount(0);
	await expect(page.getByRole('navigation', { name: 'Edition tools' }).getByRole('link', { name: 'Notebook' })).toHaveAttribute('href', '/notes');
});

test('a quiet day says so plainly', async ({ page }) => {
	await page.goto('/papers/quiet/editions/43');
	const edition = await visibleEdition(page);
	await expect(edition.getByText('Nothing new today.')).toBeVisible();
	await expect(edition.getByRole('heading', { level: 2, name: 'Writing' })).toHaveCount(0);
	await expect(edition.getByText("That's everything in Tuesday's edition.")).toBeVisible();
});

test('a partial edition shows one plain notice and a single column', async ({ page }) => {
	await page.goto('/papers/limited/editions/44');
	const edition = await visibleEdition(page);
	await expect(edition.getByText('Some sources were unavailable for this edition.')).toBeVisible();
	await expect(edition.getByRole('heading', { level: 2, name: 'Style' })).toHaveCount(0);
});

test('redirects to login without a session', async ({ browser }) => {
	const context = await browser.newContext();
	const page = await context.newPage();
	await page.goto(`${PREVIEW_URL}/papers/demo/editions/42`);
	await expect(page).toHaveURL(/\/login$/);
	await context.close();
});

test('an unknown edition is a 404', async ({ page }) => {
	const response = await page.goto('/papers/demo/editions/999');
	expect(response?.status()).toBe(404);
});

test('print hides the page tools', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	await page.emulateMedia({ media: 'print' });
	await expect(page.getByRole('navigation', { name: 'Edition tools' })).toBeHidden();
	await expect(page.getByRole('navigation', { name: 'Editions' })).toBeHidden();
	await expect(page.getByRole('button', { name: 'Finish issue' })).toBeHidden();
});

test('keeps heading levels in order', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const levels = await page
		.locator('h1, h2, h3, h4, h5, h6')
		.evaluateAll((nodes) => nodes.map((n) => Number(n.tagName.slice(1))));
	expect(levels[0]).toBe(1);
	for (let i = 1; i < levels.length; i += 1) {
		expect(levels[i]).toBeLessThanOrEqual(levels[i - 1] + 1);
	}
});

test('does not scroll sideways on a phone', async ({ page }) => {
	await page.setViewportSize({ width: 375, height: 812 });
	await page.goto('/papers/demo/editions/42');
	const overflow = await page.evaluate(
		() => document.documentElement.scrollWidth - document.documentElement.clientWidth
	);
	expect(overflow).toBeLessThanOrEqual(1);
});

test('a story opens from the keyboard', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const edition = await visibleEdition(page);
	await edition.locator('#story-writing-0 .story-open').focus();
	await page.keyboard.press('Enter');
	await expect(page).toHaveURL(/#story-writing-0$/);
	await expect(edition.locator('#story-writing-0')).toBeVisible();
});

test('every story has a control that opens it', async ({ page }) => {
	await page.goto('/papers/demo/editions/42');
	const stories = await page.locator('article.story').count();
	const openers = await page.locator('article.story > a.story-open').count();
	expect(stories).toBeGreaterThan(10);
	expect(openers).toBe(stories);
});

test.describe('on a wide screen', () => {
	test.use({ viewport: { width: 1600, height: 1000 } });

	test('the next page starts under the shorter column', async ({ page }) => {
		await page.goto('/papers/demo/editions/42');
		// Placement runs from measured heights once the page has hydrated.
		await expect(page.getByRole('button', { name: 'Print edition' })).toBeVisible();
		await page.waitForTimeout(300);
		const edition = await visibleEdition(page);

		const box = async (label: string) => {
			const found = await edition.locator(`#page-${label}`).boundingBox();
			if (!found) throw new Error(`no box for ${label}`);
			return found;
		};
		const a = await box('A1');
		const b = await box('B1');
		const c = await box('C1');

		// A1 and B1 face each other; A1 is the taller page.
		expect(b.x).toBeGreaterThan(a.x);
		expect(a.height).toBeGreaterThan(b.height);
		// C1 does not wait for A1: it goes straight under B1, a gap below it.
		expect(c.x).toBeCloseTo(b.x, 0);
		expect(c.y).toBeCloseTo(b.y + b.height + 30, 0);
		expect(c.y).toBeLessThan(a.y + a.height);
	});

	test('no column is left with a band of empty paper beside a short page', async ({ page }) => {
		await page.goto('/papers/demo/editions/42');
		await expect(page.getByRole('button', { name: 'Print edition' })).toBeVisible();
		await page.waitForTimeout(300);
		const edition = await visibleEdition(page);
		const bottoms = await edition.locator('.sheet').evaluateAll((sheets) => {
			const byColumn: Record<number, number> = {};
			for (const sheet of sheets) {
				const r = sheet.getBoundingClientRect();
				const column = Math.round(r.left);
				byColumn[column] = Math.max(byColumn[column] ?? 0, r.bottom + window.scrollY);
			}
			return Object.values(byColumn);
		});
		expect(bottoms).toHaveLength(2);
		// The columns end within about one sheet of each other.
		expect(Math.abs(bottoms[0] - bottoms[1])).toBeLessThan(1700);
	});
});

test('on a narrow screen the pages read A1, B1, C1 in order', async ({ page }) => {
	await page.setViewportSize({ width: 800, height: 900 });
	await page.goto('/papers/demo/editions/42');
	// Placement re-runs from real heights once the web fonts land, and pages
	// move between the two columns while that happens. Wait for that pass to
	// settle before reading the order, or a mid-move sheet reports top 0.
	await expect(page.getByRole('button', { name: 'Print edition' })).toBeVisible();
	await page.evaluate(() => document.fonts.ready);
	const edition = await visibleEdition(page);
	const ids = await edition.locator('.sheet').evaluateAll((sheets) =>
		sheets
			.map((s) => ({ id: s.id, top: s.getBoundingClientRect().top + window.scrollY }))
			.sort((a, b) => a.top - b.top)
			.map((s) => s.id)
	);
	expect(ids).toEqual([
		'page-A1',
		'page-B1',
		'page-C1',
		'page-D1',
		'page-E1',
		'page-Back-page'
	]);
});

test('on a narrow screen the placement is final: pages are never re-placed', async ({ page }) => {
	// Count sheet wrappers moving into or out of the two column containers,
	// watching from before hydration so a re-placement cannot hide behind
	// timing. Below 1530px the columns collapse (display:contents), so any
	// measured re-placement there is invisible and must not run: it moves
	// sheets in the DOM and briefly detaches them.
	await page.addInitScript(() => {
		// SAFETY: the init script runs before any page script, so the counter
		// exists before anything else can touch it.
		let moves = 0;
		const isWrapper = (node: Node) =>
			node instanceof Element && node.querySelector(':scope > .sheet') !== null;
		document.addEventListener('DOMContentLoaded', () => {
			const edition = document.querySelector('#edition');
			if (!edition) return;
			const observer = new MutationObserver((records) => {
				for (const record of records)
					for (const node of [...record.addedNodes, ...record.removedNodes])
						if (isWrapper(node)) moves += 1;
				document.documentElement.dataset.sheetMoves = String(moves);
			});
			for (const column of edition.children) observer.observe(column, { childList: true });
		});
	});
	await page.setViewportSize({ width: 800, height: 900 });
	await page.goto('/papers/demo/editions/42');
	// Give hydration and the web fonts their full chance to trigger it.
	await expect(page.getByRole('button', { name: 'Print edition' })).toBeVisible();
	await page.evaluate(() => document.fonts.ready);
	await page.waitForTimeout(300);
	const moves = await page.evaluate(
		() => Number(document.documentElement.dataset.sheetMoves ?? '0')
	);
	expect(moves).toBe(0);
});
