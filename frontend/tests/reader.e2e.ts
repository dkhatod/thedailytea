import { expect, test, type Page } from '@playwright/test';
import { MOVE_END_MS } from '../src/lib/reader/motion';
import { visibleEdition } from './support/visible-edition';
import { FAKE_API } from './ports';

const EDITION = '/papers/placed/editions/45';

async function openReader(page: Page, baseURL: string | undefined): Promise<void> {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
}

test('the camera settles after the opening fit and stays quiet while idle', async ({
	page,
	baseURL
}) => {
	// The measurement observer must not re-fit on a measurement that did not
	// change: that re-arms MOVE_END_MS forever and leaves .world.smooth on.
	await page.addInitScript((ms) => {
		const original = window.setTimeout;
		(window as unknown as { moveTimers: number }).moveTimers = 0;
		window.setTimeout = ((handler: TimerHandler, timeout?: number, ...args: unknown[]) => {
			if (timeout === ms) (window as unknown as { moveTimers: number }).moveTimers += 1;
			return original(handler, timeout, ...args);
		}) as typeof window.setTimeout;
	}, MOVE_END_MS);
	await openReader(page, baseURL);
	await expect(page.locator('.world')).toBeAttached();
	await page.waitForTimeout(MOVE_END_MS + 360);
	const settled = await page.evaluate(() => ({
		smooth: !!document.querySelector('.world.smooth'),
		timers: (window as unknown as { moveTimers: number }).moveTimers
	}));
	await page.evaluate(() => {
		(window as unknown as { moveTimers: number }).moveTimers = 0;
	});
	await page.waitForTimeout(800);
	const idle = await page.evaluate(() => ({
		smooth: !!document.querySelector('.world.smooth'),
		timers: (window as unknown as { moveTimers: number }).moveTimers
	}));
	expect(idle.timers, 'an idle reader arms no camera timer').toBe(0);
	expect(settled.smooth, 'the opening fit clears the moving flag').toBe(false);
	expect(idle.smooth, 'an idle reader keeps the camera still').toBe(false);
});

test('newspaper: fits the first spread, opens the gallery and steps in reading order', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.readout')).toHaveText('Fit');
	await expect(page.locator('.curated-sheet')).toHaveCount(5);
	await expect(page.locator('.tab[aria-current="page"]')).toHaveCount(2);
	await expect(page.locator('.curated-sheet [data-article-control="town-article"]').first()).toContainText('Town approves');

	await page.getByRole('button', { name: 'See all pages' }).click();
	await expect(page.locator('.range')).toHaveText('All pages');
	await expect(page.locator('.sheet-label.is-shown')).toHaveCount(5);

	await page.getByRole('button', { name: 'Return to the page' }).click();
	await expect(page.locator('.range')).toHaveText('P1–P2');

	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('P1–P2');
});

test('the reader toolbar precedes the page strip in keyboard order', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.locator('.reader-bar .brand').focus();
	await page.keyboard.press('Tab');
	await expect(page.getByRole('button', { name: 'Newspaper' })).toBeFocused();
});

test('the Edition check disclosure opens inside the A4 reader chrome', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await openReader(page, baseURL);
	const disclosure = page.locator('.stamp-disclosure');
	const summary = disclosure.locator('summary');
	await expect(summary).toBeVisible();
	await summary.click();
	await expect(disclosure).toHaveAttribute('open', '');
	const replay = disclosure.locator('.replay-lab-link a');
	await expect(replay).toBeVisible();
	const viewport = page.viewportSize()!;
	const panel = await disclosure.locator('.stamp-panel').boundingBox();
	expect(panel).not.toBeNull();
	expect(panel!.x).toBeGreaterThanOrEqual(0);
	expect(panel!.y).toBeGreaterThanOrEqual(0);
	expect(panel!.x + panel!.width).toBeLessThanOrEqual(viewport.width + 1);
	expect(panel!.y + panel!.height).toBeLessThanOrEqual(viewport.height + 1);
	const overflow = await page.evaluate(
		() => document.documentElement.scrollWidth - window.innerWidth
	);
	expect(overflow).toBeLessThanOrEqual(1);
	const disclosureBox = await disclosure.boundingBox();
	const helpBox = await page.locator('.help').boundingBox();
	if (helpBox && helpBox.width > 0) {
		const overlaps =
			disclosureBox!.x + disclosureBox!.width > helpBox.x &&
			disclosureBox!.y + disclosureBox!.height > helpBox.y &&
			helpBox.x + helpBox.width > disclosureBox!.x &&
			helpBox.y + helpBox.height > disclosureBox!.y;
		expect(overlaps).toBe(false);
	}
	await replay.focus();
	await expect(replay).toBeFocused();
});

test('a headline opens the full article, and Escape returns to the exact paper view', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await expect(page.locator('.article-surface h1')).toContainText('Town approves Main Street');
	await expect(page.locator('[data-block-index]')).toHaveCount(6);

	await page.keyboard.press('Escape');
	await expect(page.locator('.article-surface')).toHaveCount(0);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
});

test('a horizontal scroll goes back to the paper, the way it moves to the prior page', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	// The newspaper moves to its prior page on a leftward horizontal scroll
	// (dir -1); the reader backs out on the same run. TURN_TRAVEL is 96 px.
	await page.mouse.move(600, 400);
	for (let i = 0; i < 4; i += 1) await page.mouse.wheel(-30, 0);

	await expect(surface).toHaveCount(0);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
});

test('the momentum that closes the reader does not turn a page behind it', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	// Read a little way in, so a page turning behind the reader is visible.
	await page.keyboard.press('ArrowRight');
	const behind = (await page.locator('.range').textContent())!.trim();
	expect(behind).not.toBe('P1–P2');
	await page.mouse.move(600, 400);

	// Open a story from the spread on screen; off-screen sheets stay mounted
	// but are not clickable.
	await page.locator('.curated-sheet:not(.is-off) [data-article-control="story-10"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	// The run that leaves the article is the paper's own prior-page run.
	for (let i = 0; i < 4; i += 1) await page.mouse.wheel(-30, 0);
	await expect(surface).toHaveCount(0);

	// Its momentum tail is still arriving after the reader is gone.
	for (let i = 0; i < 10; i += 1) await page.mouse.wheel(-60, 0);
	await expect(page.locator('.range')).toHaveText(behind);

	// Once the tail is quiet the paper answers the wheel again.
	await page.waitForTimeout(400);
	for (let i = 0; i < 4; i += 1) await page.mouse.wheel(-30, 0);
	await expect(page.locator('.range')).not.toHaveText(behind);
});

test('dragging across the story never slides it out of the reader', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	const box = (await surface.boundingBox())!;
	const y = box.y + box.height / 2;

	// A drag across the story is a selection gesture, not a way out: reading
	// view stays still, so the surface never takes a transform.
	await page.mouse.move(box.x + box.width * 0.5, y);
	await page.mouse.down();
	await page.mouse.move(box.x + box.width * 0.5 + 160, y, { steps: 12 });
	const transform = await surface.evaluate((el) => getComputedStyle(el).transform);
	expect(transform).toBe('none');
	await page.mouse.up();

	await expect(surface).toBeVisible();
});

test('the browser back button closes the reader, and again leaves the page', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	const editionUrl = page.url();
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	await page.goBack();
	await expect(surface).toHaveCount(0);
	expect(page.url()).toBe(editionUrl);
	await expect(page.locator('.curated-sheet').first()).toBeVisible();

	await page.goBack();
	expect(page.url()).not.toBe(editionUrl);
});

test('the left arrow backs out to the exact paper view', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	const world = () => page.locator('.world').evaluate((el) => getComputedStyle(el).transform);
	// Read after the opening fit has settled: a computed transform is the
	// interpolated value while the transition runs, so reading mid-flight would
	// compare two fractions of the same curve.
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const before = await world();

	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	await page.keyboard.press('ArrowLeft');
	await expect(surface).toHaveCount(0);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
	// The camera never moved while the story was open.
	expect(await world()).toBe(before);
});

test('a vertical scroll reads the story, and never leaves it', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	await page.mouse.move(600, 400);
	for (let i = 0; i < 6; i += 1) await page.mouse.wheel(0, 120);

	await expect(surface).toBeVisible();
	expect(await surface.evaluate((el) => el.scrollTop)).toBeGreaterThan(0);
});

test('an in-app reader close pops its own history entry', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	const editionUrl = page.url();
	const before = await page.evaluate(() => ({
		state: JSON.stringify(window.history.state),
		length: window.history.length
	}));
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();
	await expect.poll(() => page.evaluate(() => window.history.length)).toBe(before.length + 1);
	expect(await page.evaluate(() => JSON.stringify(window.history.state))).not.toBe(before.state);

	await page.keyboard.press('Escape');
	await expect(surface).toHaveCount(0);
	await expect
		.poll(() => page.evaluate(() => JSON.stringify(window.history.state)))
		.toBe(before.state);

	// The entry is already popped, so the next back leaves the page.
	await page.goBack();
	expect(page.url()).not.toBe(editionUrl);
});

test('article appearance, notes and keyboard marking', async ({ page, baseURL }) => {
	// This case starts with an unmarked article. The shared stand-in also serves
	// notebook cases with persisted marks, so declare that starting state locally.
	await page.route('**/api/highlights/**', (route) => route.request().method() === 'GET' ? route.fulfill({ json: { items: [] } }) : route.continue());
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();

	await page.getByRole('button', { name: 'Reading appearance' }).click();
	await expect(page.getByRole('dialog', { name: 'Reading appearance' })).toBeVisible();
	await page.getByRole('button', { name: 'Night' }).click();
	await expect(page.locator('.article-surface')).toHaveAttribute('data-theme', 'night');
	await page.getByRole('button', { name: 'Reading appearance' }).click();
	await expect(page.getByRole('dialog', { name: 'Reading appearance' })).toHaveCount(0);

	await page.locator('[data-block-index="0"]').focus();
	await page.keyboard.press('n');
	await expect(page.getByRole('textbox', { name: 'Add comment' })).toBeEditable();

	await page.keyboard.press('Escape');
	await expect(page.getByRole('textbox', { name: 'Add comment' })).toHaveCount(0);
	await expect(page.locator('.article-surface')).toBeVisible();
});

// The comment composer must sit beside the block it was opened on, not pinned
// to the top of the gutter. Regression: the gutter composer lacked the
// `card-slot` (position:absolute) rule, so its computed `top` was ignored and it
// rendered at the top of the gutter for every block (the "top-right" report).
test('the comment composer sits beside its block, not at the top of the gutter', async ({
	page,
	baseURL
}) => {
	// A gutter needs a centred 720px column plus 286px of margin beside it.
	await page.setViewportSize({ width: 1440, height: 900 });
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
	await page.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	await expect(page.getByRole('textbox', { name: 'Add comment' })).toBeEditable();
	await page.waitForTimeout(300); // placeInline runs after first paint
	const offset = await page.evaluate(() => {
		const composer = document.querySelector('[data-inline-card="__composer"]');
		const block = document.querySelector('[data-block-index="3"]');
		if (!composer || !block) return null;
		return Math.abs(composer.getBoundingClientRect().top - block.getBoundingClientRect().top);
	});
	expect(offset).not.toBeNull();
	expect(offset!).toBeLessThan(40);
});

// Starting a comment must not move the reading. Regression: the composer was
// focused while it still sat at the top of the column, so the browser scrolled
// the article to the top and the passage ended up at the bottom of the screen.
test('starting a comment keeps the reading where it is', async ({ page, baseURL }) => {
	await page.setViewportSize({ width: 1440, height: 700 });
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await page.locator('[data-block-index="3"]').focus();
	await surface.evaluate((element) => {
		element.scrollTop = 240;
	});
	const before = await surface.evaluate((element) => element.scrollTop);
	expect(before).toBeGreaterThan(0);

	await page.keyboard.press('n');
	await expect(page.getByRole('textbox', { name: 'Add comment' })).toBeFocused();
	await expect.poll(() => surface.evaluate((element) => element.scrollTop)).toBe(before);
});

// A saved comment must keep the place its composer had: the card takes the
// offset the paragraph gives it, not the top of the column. Regression: the
// gutter re-placed from a hand-written list of causes that did not include the
// saved mark, so a new card had no measured offset and fell back to `top: 0`
// (`useMarginNotes` `replaceWhen`, `ReaderComments` `tops[id] ?? 0`).
test('a saved comment sits beside its passage, not at the top of the column', async ({
	page,
	baseURL
}) => {
	// A gutter needs a centred 720px column plus 286px of margin beside it, and
	// the passage must be far enough down the column for the top to be wrong.
	await page.setViewportSize({ width: 1440, height: 900 });
	// Start with no marked passages, so the case is the reader's first comment.
	await page.route('**/api/highlights/**', (route) =>
		route.request().method() === 'GET' ? route.fulfill({ json: { items: [] } }) : route.continue()
	);
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();
	const surface = page.locator('.article-surface');

	await page.locator('[data-block-index="3"]').focus();
	await page.keyboard.press('n');
	const field = page.getByRole('textbox', { name: 'Add comment' });
	await expect(field).toBeFocused();
	await field.fill('The card should sit beside these words.');
	const scrollWhenSaved = await surface.evaluate((element) => element.scrollTop);
	await field.press('Enter');
	await expect(page.locator('[data-comment-id]')).toHaveCount(1);

	const measured = await page.evaluate(() => {
		const card = document.querySelector('[data-inline-card]');
		const block = document.querySelector('[data-block-index="3"]');
		if (!card || !block) return null;
		return {
			cardTop: card.getBoundingClientRect().top,
			blockTop: block.getBoundingClientRect().top,
			styleTop: (card as HTMLElement).style.top
		};
	});
	expect(measured).not.toBeNull();
	// Beside the words it quotes, not at the article's first line.
	expect(Math.abs(measured!.cardTop - measured!.blockTop)).toBeLessThan(40);
	// And the reading has not moved to the top either.
	expect(await surface.evaluate((element) => element.scrollTop)).toBe(scrollWhenSaved);
});

test('magazine: folds back to its cover, and opens on the title leaf', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'magazine');
	// Page 1 sits on the right of the opening spread, as in a real magazine.
	await expect(page.locator('.magazine-book .book-page')).toHaveCount(2);
	await expect(page.locator('.range')).toHaveText('P1');

	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await expect(page.locator('.thumb')).toHaveCount(5);
	await expect(page.locator('.book-page')).toHaveCount(1);

	await page.locator('.thumb').first().click();
	await expect(page.locator('.range')).toHaveText('P1', { timeout: 2500 });
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('P1', { timeout: 2500 });
});

test('single page: one page at a time, with the gallery as the outer rung', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Single page' }).click();
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'single');
	await expect(page.locator('.range')).toHaveText('P1');
	await expect(page.locator('.readout')).toHaveText('Fit');

	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P2');
	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('P1');

	// The stack also moves with the arrow keys that point at it.
	await page.keyboard.press('ArrowDown');
	await expect(page.locator('.range')).toHaveText('P2');
	await page.keyboard.press('ArrowUp');
	await expect(page.locator('.range')).toHaveText('P1');

	await page.getByRole('button', { name: 'See all pages' }).click();
	await expect(page.locator('.range')).toHaveText('All pages');
	await page.getByRole('button', { name: 'Return to the page' }).click();
	await expect(page.locator('.range')).toHaveText('P1');
});

test('newspaper: one spread at a time, and zooming out past a page opens the gallery', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	// Three sheets are off the open spread, so the next desk row cannot peek in.
	await expect(page.locator('.curated-sheet.is-off')).toHaveCount(3);
	await expect(page.locator('.curated-sheet.is-off .curated-page').first()).toBeAttached();

	// The ladder's last rung is the contact sheet, not a wall.
	await page.getByRole('button', { name: 'Zoom out' }).click();
	await expect(page.locator('.range')).toHaveText('All pages');
	await expect(page.getByRole('button', { name: 'Zoom out' })).toBeDisabled();
});

test('zooming in from the gallery opens the page under the pointer', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'See all pages' }).click();
	await expect(page.locator('.range')).toHaveText('All pages');
	// The desk settles before the pointer can be trusted to land on a sheet.
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);

	const sheet = page.locator('[data-sheet="P5"]');
	const box = await sheet.boundingBox();
	await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, -120);
	await page.keyboard.up('Control');
	await expect(page.locator('.range')).toHaveText('P5', { timeout: 2500 });
});

test('gallery remembers the open spread and pointer zoom fits the selected newspaper spread', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await page.getByRole('button', { name: 'See all pages' }).click();
	await expect(page.locator('.curated-sheet.is-gallery-current')).toHaveCount(2);
	await expect(page.locator('[data-sheet="P3"].is-gallery-current')).toHaveCount(1);
	await expect(page.locator('[data-sheet="P4"].is-gallery-current')).toHaveCount(1);
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const box = await page.locator('[data-sheet="P5"]').boundingBox();
	await page.mouse.move(box!.x + box!.width * 0.15, box!.y + box!.height * 0.15);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, -120);
	await page.mouse.wheel(0, -120);
	await page.keyboard.up('Control');
	await expect(page.locator('.range')).toHaveText('P5');
	await expect(page.locator('.readout')).toHaveText('Fit');
	await expect(page.locator('.curated-sheet.is-gallery-current')).toHaveCount(0);
	const stage = await page.locator('.stage').boundingBox();
	const focused = await page.locator('[data-sheet="P5"]').boundingBox();
	expect(focused!.x).toBeGreaterThanOrEqual(stage!.x - 2);
	expect(focused!.x + focused!.width).toBeLessThanOrEqual(stage!.x + stage!.width + 2);
	expect(focused!.y).toBeGreaterThanOrEqual(stage!.y - 2);
	expect(focused!.y + focused!.height).toBeLessThanOrEqual(stage!.y + stage!.height + 2);
});

test('newspaper arrows slide in the requested axis even across shelf rows', async ({ page, baseURL }) => {
	// Wait for the slide to actually move instead of sampling a fixed two frames:
	// under load the first animation frames can still be at the identity transform.
	const slideDelta = () =>
		page.locator('.page-slide').first().evaluate(async (element) => {
			let matrix = new DOMMatrixReadOnly(getComputedStyle(element).transform);
			for (let frame = 0; frame < 120; frame++) {
				if (Math.abs(matrix.m41) + Math.abs(matrix.m42) > 1) break;
				await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
				matrix = new DOMMatrixReadOnly(getComputedStyle(element).transform);
			}
			return { x: matrix.m41, y: matrix.m42 };
		});

	await openReader(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.page-slide[data-axis="x"]')).toHaveCount(2);
	const horizontal = await slideDelta();
	expect(horizontal.x).toBeLessThan(-1);
	expect(Math.abs(horizontal.y)).toBeLessThan(1);
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await expect(page.locator('.page-slide')).toHaveCount(0);
	await page.keyboard.press('ArrowDown');
	await expect(page.locator('.page-slide[data-axis="y"]')).toHaveCount(2);
	const vertical = await slideDelta();
	expect(vertical.y).toBeLessThan(-1);
	expect(Math.abs(vertical.x)).toBeLessThan(1);
	await expect(page.locator('.range')).toHaveText('P5');
	await expect(page.locator('.page-slide')).toHaveCount(0);
	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.page-slide[data-axis="x"]')).toHaveCount(2);
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await expect(page.locator('.page-slide')).toHaveCount(0);
	await page.keyboard.press('ArrowUp');
	await expect(page.locator('.page-slide[data-axis="y"]')).toHaveCount(2);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.page-slide')).toHaveCount(0);
});

test('fitted magazine drag lifts only the leaf, not the whole book', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.range')).toHaveText('P1');
	await expect(page.locator('.world')).toHaveClass(/smooth/);
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const book = await page.locator('.magazine-book').boundingBox();
	const world = await page.locator('.world').evaluate((el) => getComputedStyle(el).transform);
	const start = { x: book!.x + book!.width * 0.8, y: book!.y + book!.height * 0.5 };
	await page.mouse.move(start.x, start.y);
	await page.mouse.down();
	await page.mouse.move(start.x - 90, start.y, { steps: 5 });
	await expect(page.locator('.leaf')).toHaveCount(1);
	const angle = await page.locator('.leaf').evaluate((el) => getComputedStyle(el).transform);
	expect(angle).not.toBe('none');
	expect(await page.locator('.world').evaluate((el) => getComputedStyle(el).transform)).toBe(world);
	await page.mouse.up();
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
});

test('a canceled magazine drag retracts the leaf and permits another turn', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const book = await page.locator('.magazine-book').boundingBox();
	const start = { x: book!.x + book!.width * 0.8, y: book!.y + book!.height * 0.5 };
	await page.mouse.move(start.x, start.y);
	await page.mouse.down();
	await page.mouse.move(start.x - 35, start.y, { steps: 3 });
	await expect(page.locator('.leaf')).toHaveCount(1);
	await page.locator('.stage').dispatchEvent('pointercancel', { pointerId: 1, pointerType: 'mouse', bubbles: true });
	await page.mouse.up();
	await expect(page.locator('.leaf')).toHaveCount(0);
	await expect(page.locator('.range')).toHaveText('P1');
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
});

test('a horizontal magazine trackpad swipe lifts a leaf and turns just once', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.world')).toHaveClass(/smooth/);
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const world = await page.locator('.world').evaluate((el) => getComputedStyle(el).transform);
	const book = await page.locator('.magazine-book').boundingBox();
	await page.mouse.move(book!.x + book!.width * 0.8, book!.y + book!.height * 0.5);
	await page.mouse.wheel(48, 0);
	await expect(page.locator('.leaf')).toHaveCount(1);
	expect(await page.locator('.world').evaluate((el) => getComputedStyle(el).transform)).toBe(world);
	await page.mouse.wheel(55, 0);
	await page.mouse.wheel(250, 0);
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
	await expect(page.locator('.range')).toHaveText('P2–P3');
});

test('a short magazine drag settles its leaf back without moving the book', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.world')).toHaveClass(/smooth/);
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	const book = await page.locator('.magazine-book').boundingBox();
	const start = { x: book!.x + book!.width * 0.8, y: book!.y + book!.height * 0.5 };
	await page.mouse.move(start.x, start.y);
	await page.mouse.down();
	await page.mouse.move(start.x - 35, start.y, { steps: 3 });
	await expect(page.locator('.leaf')).toHaveCount(1);
	await page.mouse.up();
	await expect(page.locator('.leaf')).toHaveCount(0);
	await expect(page.locator('.range')).toHaveText('P1');
});

test('tapping a page in the gallery frames it at fit, not a corner zoom', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'See all pages' }).click();
	await expect(page.locator('.range')).toHaveText('All pages');
	// The desk settles before the pointer can be trusted to land on a sheet.
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);

	// The tap lands in a corner of the thumbnail; the page must still open
	// centred at the fit scale, not zoomed onto the tapped corner.
	const sheet = page.locator('[data-sheet="P5"]');
	const box = await sheet.boundingBox();
	await page.mouse.click(box!.x + box!.width * 0.2, box!.y + box!.height * 0.2);
	await expect(page.locator('.range')).toHaveText('P5', { timeout: 2500 });
	await expect(page.locator('.readout')).toHaveText('Fit', { timeout: 2500 });
});

test('newspaper: arrow keys turn pages even while zoomed', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Zoom in' }).click();
	await expect(page.locator('.readout')).toHaveText('122%');

	// Left and right always turn the paper; they do not pan a zoomed page.
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4', { timeout: 2500 });
	await expect(page.locator('.readout')).toHaveText('122%');

	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('P1–P2', { timeout: 2500 });
	await expect(page.locator('.readout')).toHaveText('122%');
});

test('zoomed, the wheel pans to the resting edge before it can turn', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	// A fit newspaper spread here fits the stage even at 122%, so pinch in
	// until it overflows and there is paper to pan.
	await page.getByRole('button', { name: 'Zoom in' }).click();
	await expect(page.locator('.world')).toHaveClass(/smooth/);
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
	await page.mouse.move(600, 400);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, -2000);
	await page.keyboard.up('Control');
	// The pinch eases in without the CSS transition, so wait on the readout.
	await expect(page.locator('.readout')).toHaveText('149%');
	await page.waitForTimeout(350);
	await page.keyboard.down('Control');
	await page.mouse.wheel(0, -2000);
	await page.keyboard.up('Control');
	await expect(page.locator('.readout')).toHaveText('182%');
	await page.waitForTimeout(350);

	// The spread overflows the stage: the wheel moves the paper, and keeps
	// moving it until the right edge rests 24 px from the stage edge.
	// No turn, no arming, from mid-spread.
	const before = await page.locator('.world').evaluate((el) => getComputedStyle(el).transform);
	await page.mouse.wheel(600, 0);
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await expect(page.locator('.edge-hint')).toHaveCount(0);
	const after = await page.locator('.world').evaluate((el) => getComputedStyle(el).transform);
	expect(after).not.toBe(before);

	// A fresh run at the resting edge arms the turn: a visible hint, no turn.
	await page.waitForTimeout(400);
	await page.mouse.wheel(120, 0);
	await expect(page.locator('.edge-hint')).toBeVisible();
	await expect(page.locator('.range')).toHaveText('P1–P2');

	// And the next fresh run turns exactly one spread.
	await page.waitForTimeout(400);
	await page.mouse.wheel(120, 0);
	await expect(page.locator('.range')).toHaveText('P3–P4', { timeout: 2500 });
});

test('article appearance: font and text size reach the reading surface', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	await expect(page.locator('.article-surface')).toBeVisible();

	const bodySize = () =>
		page.locator('.article-surface .body').evaluate((el) => getComputedStyle(el).fontSize);
	const before = await bodySize();

	await page.getByRole('button', { name: 'Reading appearance' }).click();
	await expect(page.getByRole('dialog', { name: 'Reading appearance' })).toBeVisible();
	await page.getByRole('button', { name: 'Sans' }).click();
	await expect(page.locator('.article-surface')).toHaveAttribute('data-font', 'sans');
	for (let i = 0; i < 2; i += 1) {
		await page.getByRole('button', { name: 'Larger article text' }).click();
	}
	await page.getByRole('button', { name: 'Reading appearance' }).click();

	expect(Number.parseFloat(await bodySize())).toBeGreaterThan(Number.parseFloat(before));
});

test('magazine: the last leaf closes onto the cover, and the loop keeps going', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.range')).toHaveText('P1');

	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P4–P5', { timeout: 2500 });
	// Past the last leaf the book closes onto its cover rather than stopping.
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P1', { timeout: 2500 });
});

test('magazine: the gallery is the cover, and it opens onto a page', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.range')).toHaveText('P1');

	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await expect(page.locator('.thumb')).toHaveCount(5);

	// A tap on a contents thumbnail opens its spread.
	await page.locator('.thumb', { hasText: 'P3' }).click();
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });

	// The cover is the gallery rung: open it, then the button takes you back.
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await page.getByRole('button', { name: 'Return to the pages' }).click();
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
});

test('magazine: a cover tap opens its real spread in one snapshot flight', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.range')).toHaveText('P1');

	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await expect(page.locator('.thumb')).toHaveCount(5);

	// Native images travel directly from the thumbnails to the actual spread;
	// there is no preliminary cover enlargement or duplicate rendering overlay.
	await page.locator('.thumb', { hasText: 'P3' }).click();
	await expect(page.locator('html')).toHaveAttribute('data-vt-cover-zoom');
	await expect(page.locator('.cover-zoom')).toHaveCount(0);
	await expect(page.locator('.world')).not.toHaveClass(/is-veiled|smooth/);
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-cover-zoom');
	await expect(page.locator('.range')).toHaveText('P2–P3');
	await expect(page.locator('.magazine-book .book-page')).toHaveCount(2);
});

test('magazine: a cover tap opens directly, with no flight, under reduced motion', async ({
	page,
	baseURL
}) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await expect(page.locator('.range')).toHaveText('P1');

	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover', { timeout: 2500 });
	await page.locator('.thumb', { hasText: 'P3' }).click();
	await expect(page.locator('.range')).toHaveText('P2–P3', { timeout: 2500 });
	await expect(page.locator('.cover-zoom')).toHaveCount(0);
});

test('the paper remembers the page you were reading', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4');

	await page.reload({ waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.range')).toHaveText('P3–P4');
});

test('a failed plan slice keeps the saved page and its Retry restores it', async ({ page, baseURL }) => {
	await openReader(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4');
	const savedPage = () =>
		page.evaluate(() => {
			const all = JSON.parse(localStorage.getItem('tdt-reader-pos-v1') ?? '{}') as Record<
				string,
				{ frames?: Record<string, number> }
			>;
			return Object.values(all).some((entry) => entry?.frames?.a4 === 2);
		});
	await expect.poll(savedPage).toBe(true);
	let failing = true;
	await page.route(/\/api\/editions\/[^/]+\/plan\/a4\?page=2$/, async (route) => {
		if (failing) await route.fulfill({ status: 503, body: '' });
		else await route.continue();
	});
	await page.reload({ waitUntil: 'domcontentloaded' });
	await expect(page.locator('.frame-notice')).toContainText('The edition could not be loaded. Try again.');
	await page.waitForTimeout(100);
	expect(await savedPage()).toBe(true);
	failing = false;
	await page.getByRole('button', { name: 'Retry' }).click();
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await expect(page.locator('.curated-sheet')).toHaveCount(5);
});

test('a reader action while the plan is still slicing keeps the page they chose', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await expect
		.poll(() =>
			page.evaluate(() => {
				const all = JSON.parse(localStorage.getItem('tdt-reader-pos-v1') ?? '{}') as Record<
					string,
					{ frames?: Record<string, number> }
				>;
				return Object.values(all).some((entry) => entry?.frames?.a4 === 2);
			})
		)
		.toBe(true);
	let release!: () => void;
	const held = new Promise<void>((resolve) => {
		release = resolve;
	});
	await page.route(/\/api\/editions\/[^/]+\/plan\/a4\?page=2$/, async (route) => {
		await held;
		await route.continue();
	});
	await page.reload({ waitUntil: 'domcontentloaded' });
	await expect(page.locator('.curated-sheet')).toHaveCount(1);
	await page.getByRole('button', { name: 'Single page' }).click();
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'single');
	release();
	await expect(page.locator('.curated-sheet')).toHaveCount(5);
	await expect(page.locator('.range')).toHaveText('P1');
});

test('newspaper keeps only the open and adjacent spreads ready for fast turns', async ({ page, baseURL }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'domcontentloaded' });
	await expect(page.locator('.range')).toHaveText('P1–P2');
	const visibility = () => page.locator('.curated-sheet').evaluateAll((sheets) =>
		Object.fromEntries(sheets.map((sheet) => [
			sheet.getAttribute('data-sheet'), getComputedStyle(sheet).contentVisibility
		]))
	);
	expect(await visibility()).toMatchObject({ P1: 'visible', P2: 'visible', P3: 'visible', P4: 'visible', P5: 'auto' });
	await page.locator('.stage').hover();
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.page-slide.enter .curated-sheet').first()).toHaveCSS('content-visibility', 'visible');
	await expect(page.locator('.range')).toHaveText('P3–P4');
	await page.waitForTimeout(350);
	await page.keyboard.press('ArrowLeft');
	await expect(page.locator('.range')).toHaveText('P1–P2');
	expect(await visibility()).toMatchObject({ P5: 'auto' });
});

test('newspaper keeps down and up wheel turns paint-ready too', async ({ page, baseURL }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'domcontentloaded' });
	await expect(page.locator('.range')).toHaveText('P1–P2');
	await page.locator('.stage').hover();
	for (const [deltaY, range, incoming] of [
		[120, 'P3–P4', 'P3'],
		[-120, 'P1–P2', 'P1']
	] as const) {
		await expect(page.locator(`.world .curated-sheet[data-sheet="${incoming}"]`)).toHaveCSS('content-visibility', 'visible');
		await page.mouse.wheel(0, deltaY);
		await expect(page.locator('.page-slide.enter[data-axis="y"] .curated-sheet').first()).toHaveCSS('content-visibility', 'visible');
		await expect(page.locator('.range')).toHaveText(range);
		await page.waitForTimeout(350);
	}
	await expect(page.locator('.world .curated-sheet[data-sheet="P5"]')).toHaveCSS('content-visibility', 'auto');
});

test('an off-screen sheet keeps its printed size, so it can be skipped safely', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	// Every page is mounted in every rung, and only the open spread is on screen.
	// `content-visibility: auto` may then skip style, layout and raster for the
	// rest — but only because the composed box fixes each sheet's own size. If a
	// sheet ever grew from its content, it would shift the desk as it woke up.
	const sizes = await page.evaluate(() => {
		const box = (key: string) => {
			const element = document.querySelector(`[data-sheet="${key}"]`) as HTMLElement;
			return { w: element.offsetWidth, h: element.offsetHeight };
		};
		const off = document.querySelector('[data-sheet="P5"]') as HTMLElement;
		return {
			onScreen: box('P1'),
			offScreen: box('P5'),
			skippable: getComputedStyle(off).contentVisibility
		};
	});
	expect(sizes.skippable).toBe('auto');
	expect(sizes.offScreen).toEqual(sizes.onScreen);
	expect(sizes.offScreen).toEqual({ w: 794, h: 1123 });
});

test('settings change paper, and a mode change reports a real save', async ({ page, baseURL }) => {
	await page.route('**/api/reader-prefs', (route) =>
		route.fulfill({
			status: 200,
			contentType: 'application/json',
			body: JSON.stringify({ saved: true })
		})
	);
	await openReader(page, baseURL);
	await page.getByRole('button', { name: 'Magazine' }).click();
	await page.getByRole('button', { name: 'Reader settings' }).click();
	await expect(page.getByRole('dialog', { name: 'Reading preferences' })).toBeVisible();
	await page.getByRole('button', { name: 'Bright' }).click();
	await expect(page.locator('.reader-surface')).toHaveAttribute('data-paper', 'bright');
	await expect(page.getByText(/Saved\. Your reading preferences follow you/)).toBeVisible({
		timeout: 4000
	});
	await page.getByRole('button', { name: 'Newsprint' }).click();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('dialog', { name: 'Reading preferences' })).toHaveCount(0);
});

test.describe('narrow screen', () => {
	test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

	test('first visit opens Single, with a two-row bar and no horizontal overflow', async ({
		page,
		baseURL
	}) => {
		await openReader(page, baseURL);
		await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'single');
		await expect(page.locator('.range')).toHaveText('P1');
		const bar = await page.locator('.reader-bar').evaluate((element) => element.clientHeight);
		// Two rows, not an exact height: Linux and macOS resolve the same font
		// stack to different line boxes, and CI measured 115px against a 100px
		// bound. A third row would land near 170, so 160 still discriminates.
		expect(bar).toBeLessThan(160);
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - window.innerWidth
		);
		expect(overflow).toBeLessThanOrEqual(1);
		await expect(page.locator('.tab')).toHaveCount(5);
	});

	test('the article reader is the reading surface', async ({ page, baseURL }) => {
		await openReader(page, baseURL);
		await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
		await expect(page.locator('.article-surface')).toBeVisible();
		await expect(page.locator('.article-surface h1')).toBeVisible();
		await expect(page.locator('.article-bar')).toBeVisible();
	});

	test('magazine is one whole page per turn on a phone', async ({ page, baseURL }) => {
		await openReader(page, baseURL);
		await page.getByRole('button', { name: 'Magazine' }).click();
		await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'magazine');
		// One page, not a spread: a spread at this width is unreadable.
		await expect(page.locator('.magazine-book .book-page')).toHaveCount(1);
		await expect(page.locator('.magazine-book.is-single')).toHaveCount(1);
		await page.keyboard.press('ArrowRight');
		await expect(page.locator('.range')).toHaveText('P2', { timeout: 2500 });
	});

	test('newspaper is one readable page per turn, and every bar target is 44 px', async ({
		page,
		baseURL
	}) => {
		await openReader(page, baseURL);
		await page.getByRole('button', { name: 'Newspaper' }).click();
		await expect(page.locator('.reader-surface')).toHaveAttribute('data-mode', 'newspaper');
		await expect(page.locator('.range')).toHaveText('P1');
		await expect(page.locator('.tab[aria-current="page"]')).toHaveCount(1);
		const sheet = await page.locator('.curated-sheet[data-sheet="P1"]').boundingBox();
		expect(sheet!.width).toBeGreaterThanOrEqual(330);
		const targets = await page.locator('.reader-bar button, .reader-bar a').evaluateAll((els) =>
			els
				.filter((el) => {
					const rect = el.getBoundingClientRect();
					return getComputedStyle(el).visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
				})
				.map((el) => {
					const rect = el.getBoundingClientRect();
					return {
						label: el.getAttribute('aria-label') ?? el.textContent?.trim(),
						w: rect.width,
						h: rect.height
					};
				})
		);
		expect(targets.filter((target) => target.w < 44 || target.h < 44)).toEqual([]);
		await page.keyboard.press('ArrowRight');
		await expect(page.locator('.range')).toHaveText('P2');
	});

	test('the Edition check disclosure and its opened Replay lab link meet 44 px', async ({
		page,
		baseURL
	}) => {
		await openReader(page, baseURL);
		const disclosure = page.locator('.stamp-disclosure');
		const summary = disclosure.locator('summary');
		await expect(summary).toBeVisible();
		const smallTargets = (selector: string) =>
			page.locator(selector).evaluateAll((els) =>
				els
					.filter((el) => {
						const rect = el.getBoundingClientRect();
						return (
							getComputedStyle(el).visibility !== 'hidden' &&
							getComputedStyle(el).display !== 'none' &&
							rect.width > 0 &&
							rect.height > 0
						);
					})
					.map((el) => {
						const rect = el.getBoundingClientRect();
						return {
							label: el.getAttribute('aria-label') ?? el.textContent?.trim(),
							w: rect.width,
							h: rect.height
						};
					})
					.filter((box) => box.w < 44 || box.h < 44)
			);
		const closedSmall = await smallTargets('.stamp-disclosure summary');
		await summary.tap();
		await expect(disclosure).toHaveAttribute('open', '');
		const replay = disclosure.locator('.replay-lab-link a');
		await expect(replay).toBeVisible();
		const openedSmall = await smallTargets(
			'.stamp-disclosure summary, .stamp-disclosure .replay-lab-link a'
		);
		expect({ closedSmall, openedSmall }).toEqual({ closedSmall: [], openedSmall: [] });
		for (const target of [summary, replay]) {
			expect(
				await target.evaluate((el) => {
					const rect = el.getBoundingClientRect();
					const hit = document.elementFromPoint(
						rect.x + rect.width / 2,
						rect.y + rect.height / 2
					);
					return hit === el || el.contains(hit) || hit?.closest('a,summary') === el;
				})
			).toBe(true);
		}
		const viewport = page.viewportSize()!;
		const panel = await disclosure.locator('.stamp-panel').boundingBox();
		expect(panel).not.toBeNull();
		expect(panel!.x).toBeGreaterThanOrEqual(0);
		expect(panel!.y).toBeGreaterThanOrEqual(0);
		expect(panel!.x + panel!.width).toBeLessThanOrEqual(viewport.width + 1);
		expect(panel!.y + panel!.height).toBeLessThanOrEqual(viewport.height + 1);
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - window.innerWidth
		);
		expect(overflow).toBeLessThanOrEqual(1);
		await summary.focus();
		await page.keyboard.press('Enter');
		await expect(disclosure).not.toHaveAttribute('open', '');
	});

	test('the all-pages overview is a scrollable grid of 44 px page buttons', async ({
		page,
		baseURL
	}) => {
		await openReader(page, baseURL);
		await page.getByRole('button', { name: 'See all pages' }).click();
		await expect(page.locator('.range')).toHaveText('All pages');
		const buttons = page.locator('.narrow-overview button');
		await expect(buttons).toHaveCount(5);
		const boxes = await buttons.evaluateAll((els) =>
			els.map((el) => {
				const rect = el.getBoundingClientRect();
				return { w: rect.width, h: rect.height };
			})
		);
		expect(boxes.filter((box) => box.w < 44 || box.h < 44)).toEqual([]);
		await buttons.filter({ hasText: 'P3' }).click();
		await expect(page.locator('.range')).toHaveText('P3');
		await page.keyboard.press('Escape');
		await expect(page.locator('.range')).toHaveText('All pages');
		await page.keyboard.press('Escape');
		await expect(page.locator('.range')).toHaveText('P3');
	});

	test('phone settings and article controls meet 44 px, and Escape returns focus to the trigger', async ({
		page,
		baseURL
	}) => {
		await openReader(page, baseURL);
		const settings = page.getByRole('button', { name: 'Reader settings' });
		await settings.click();
		await expect(page.getByRole('dialog', { name: 'Reading preferences' })).toBeVisible();
		const smallSettings = await page.locator('.sheet button, .sheet input').evaluateAll((els) =>
			els
				.filter((el) => {
					const rect = el.getBoundingClientRect();
					return getComputedStyle(el).visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
				})
				.map((el) => {
					const rect = el.getBoundingClientRect();
					return { label: el.getAttribute('aria-label') ?? el.textContent?.trim(), w: rect.width, h: rect.height };
				})
				.filter((box) => box.w < 44 || box.h < 44)
		);
		expect(smallSettings).toEqual([]);
		await page.getByRole('button', { name: 'Bright' }).focus();
		await page.keyboard.press('Escape');
		await expect(settings).toBeFocused();

		await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
		await expect(page.locator('.article-surface')).toBeVisible();
		await expect(page.locator('.article-surface [data-block-index]').first()).toBeVisible();
		const trigger = page.getByRole('button', { name: 'Reading appearance' });
		const smallArticle = await page
			.locator(
				'.article-bar button, .article-bar a, .article-surface .meta button, .article-surface .meta a, .article-tail button'
			)
			.evaluateAll((els) =>
				els
					.filter((el) => {
						const rect = el.getBoundingClientRect();
						return getComputedStyle(el).visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
					})
					.map((el) => {
						const rect = el.getBoundingClientRect();
						return { label: el.getAttribute('aria-label') ?? el.textContent?.trim(), w: rect.width, h: rect.height };
					})
					.filter((box) => box.w < 44 || box.h < 44)
			);
		expect(smallArticle).toEqual([]);
		const dismiss = page.locator('.article-tail .not-this-one');
		await page.evaluate(() => document.fonts.ready);
		await page.locator('.article-surface').evaluate((el) => el.scrollTo(0, el.scrollHeight));
		await expect(dismiss).toBeInViewport();
		const dismissBox = await dismiss.boundingBox();
		expect(dismissBox!.width).toBeGreaterThanOrEqual(44);
		expect(dismissBox!.height).toBeGreaterThanOrEqual(44);
		expect(
			await dismiss.evaluate((el) => {
				const rect = el.getBoundingClientRect();
				const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
				return hit === el || el.contains(hit);
			})
		).toBe(true);
		await dismiss.tap();
		await expect(page.locator('.article-tail .not-this-one-note')).toHaveText(
			'Noted. The paper will not offer this again.'
		);
		await trigger.click();
		await expect(trigger).toHaveAttribute('aria-expanded', 'true');
		const smallPopover = await page.locator('.appearance button').evaluateAll((els) =>
			els
				.filter((el) => {
					const rect = el.getBoundingClientRect();
					return getComputedStyle(el).visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
				})
				.map((el) => {
					const rect = el.getBoundingClientRect();
					return { label: el.getAttribute('aria-label') ?? el.textContent?.trim(), w: rect.width, h: rect.height };
				})
				.filter((box) => box.w < 44 || box.h < 44)
		);
		expect(smallPopover).toEqual([]);
		await page.getByRole('button', { name: 'Larger article text' }).click();
		await page.keyboard.press('Escape');
		await expect(trigger).toHaveAttribute('aria-expanded', 'false');
		await expect(trigger).toBeFocused();
	});

	test('a double tap toggles the zoom, and the zoom has a ceiling', async ({ page, baseURL }) => {
		await openReader(page, baseURL);
		await expect(page.locator('.readout')).toHaveText('Fit');
		const stage = await page.locator('.stage').boundingBox();
		// Empty desk above the page: a tap on a sheet is a page jump.
		const x = stage!.x + stage!.width / 2;
		const y = stage!.y + 20;
		// Two touch taps, dispatched together: Playwright's own taps are a round
		// trip apart and can exceed the double-tap window under load.
		await page.evaluate(
			({ x, y }) => {
				const stage = document.querySelector('.stage');
				if (!stage) return;
				for (let i = 0; i < 2; i += 1) {
					for (const type of ['pointerdown', 'pointerup']) {
						stage.dispatchEvent(
							new PointerEvent(type, {
								clientX: x,
								clientY: y,
								pointerType: 'touch',
								isPrimary: true,
								button: 0,
								bubbles: true
							})
						);
					}
				}
			},
			{ x, y }
		);
		await expect(page.locator('.readout')).toHaveText('150%', { timeout: 2000 });

		const zoomIn = page.getByRole('button', { name: 'Zoom in' });
		for (let step = 0; step < 14 && (await zoomIn.isEnabled()); step += 1) {
			await zoomIn.click();
		}
		await expect(page.locator('.readout')).toHaveText('240%');
		await expect(zoomIn).toBeDisabled();
	});
});

test.describe('reduced motion', () => {
	test.use({ reducedMotion: 'reduce' });

	test('a magazine turn is immediate, with no leaf left on screen', async ({ page, baseURL }) => {
		await openReader(page, baseURL);
		await page.getByRole('button', { name: 'Magazine' }).click();
		await page.keyboard.press('ArrowLeft');
		await expect(page.locator('.range')).toHaveText('Cover', { timeout: 500 });
		await expect(page.locator('.leaf')).toHaveCount(0);
	});
});

test.describe('the saved motion setting', () => {
	// Not the system query: a reader who chose "reduce" in the reader's own
	// settings. The camera honored it, and the desk used to glide anyway.
	test.beforeEach(async ({ page }) => {
		await page.addInitScript(() => {
			window.localStorage.setItem(
				'tdt-reader-settings-v1',
				JSON.stringify({ pace: 'paper', pages: 2, textSize: 17, turn: 'none', motion: 'reduce' })
			);
		});
	});

	test('is honored by the desk, not just the camera', async ({ page, baseURL }) => {
		await openReader(page, baseURL);
		await expect(page.locator('.reader-surface')).toHaveAttribute('data-motion', 'reduce');

		await page.getByRole('button', { name: 'See all pages' }).click();
		// The rung change still happens, but nothing rides a transition: the
		// camera cuts to the contact sheet and the sheets are already there.
		await expect(page.locator('.range')).toHaveText('All pages');
		const running = await page.evaluate(() =>
			[...document.querySelectorAll('.world > div')].filter((element) =>
				element.getAnimations().some((animation) => animation.playState === 'running')
			).length
		);
		expect(running).toBe(0);
	});
});

test.describe('without JavaScript', () => {
	test.use({ javaScriptEnabled: false });

	test('the whole edition is still readable in semantic order', async ({ page, baseURL }) => {
		await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
		await page.goto(EDITION);
		const edition = await visibleEdition(page);
		await expect(edition.getByText('Town approves Main Street bike corridor after two-year debate')).toBeVisible();
		await expect(page.locator('.reader-bar')).toHaveCount(0);
	});
});

/**
 * [Memory2 phase 2 — authored, FIXME, not run] The reading is measured through the one write
 * path: a scroll sends depth, leaving early sends the pass that overrides it, and "Not this one"
 * sends the dismissal. Asserted against the stand-in API's `__reads` row, which is the fact the
 * record would hold (ADR-0096 amendment 1 §2, §4).
 *
 * FIXME: a browser read-back needs an API-served edition that also has a page plan; the stand-in
 * API serves the placed fixture without a plan and the curated plan without an item version a
 * mark can bind to, so `recordOpen`/`noteDepth`/`recordSeen`/`dismiss` cannot all be read back
 * here yet. Phase 6's panel case (counts from `GET /v1/reads/summary`) is where the read-back
 * belongs.
 */
test.fixme('[Memory2] a scroll measures the reading, and "Not this one" records the refusal', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.request.post(`${FAKE_API}/__reset`);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	// The whole way down, then out inside ten seconds: a pass that keeps the depth it reached.
	await surface.evaluate((element) => element.scrollTo({ top: element.scrollHeight }));
	await page.getByRole('button', { name: 'Not this one' }).click();
	await page.keyboard.press('Escape');
	await expect(surface).toHaveCount(0);

	await expect
		.poll(async () => (await (await page.request.get(`${fake}/__reads`)).json()).reads.length)
		.toBeGreaterThan(0);
	const { reads } = await (await page.request.get(`${fake}/__reads`)).json();
	const row = reads[0];
	expect(row.opened).toBe(true);
	expect(row.depth_bp).toBeGreaterThan(0);
	expect(row.passed).toBe(true);
	expect(row.dismissed).toBe(true);
});

/**
 * [Memory2 phase 2] The reader's own word about a piece: a quiet control at the end of the
 * article, and a sentence that says what it did. No network is asserted here — the fixture
 * paper has no edition id — but the control a reader actually presses is proved reachable and
 * wired (amendment 1 "Answers" Q1).
 */
test('[Memory2] the article offers a quiet "Not this one" that says what it did', async ({
	page,
	baseURL
}) => {
	await openReader(page, baseURL);
	await page.locator('.curated-sheet [data-article-control="town-article"]').first().click();
	const surface = page.locator('.article-surface');
	await expect(surface).toBeVisible();

	const control = page.getByRole('button', { name: 'Not this one' });
	await expect(control).toBeVisible();
	await control.click();
	await expect(surface.getByText('Noted. The paper will not offer this again.')).toBeVisible();
});
