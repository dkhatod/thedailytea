import { test, expect } from '@playwright/test';

const SETTINGS = '/papers/00000000-0000-4000-8000-000000000007/settings';

test.beforeEach(async ({ context }) => {
	const port = process.env.WORKSPACE_TEST_PORT ?? '4173';
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${port}` }]);
});

test('opens the first folio with its groups collapsed', async ({ page }) => {
	await page.goto(SETTINGS);
	const section = page.getByTestId('section-card').first();
	await expect(section.getByTestId('outline-open')).toHaveAttribute('aria-expanded', 'true');
	const folio = page.getByTestId('section-folio').first();
	const groups = folio.locator('details.folio-group');
	for (const group of await groups.all()) await expect(group).not.toHaveAttribute('open');
	await groups.first().locator('summary').click();
	await expect(groups.first()).toHaveAttribute('open');
});

test('folio uses the study’s paper, typography and illustrated block rows', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	await expect(folio).toHaveCSS('background-color', 'rgb(249, 247, 237)');
	await expect(folio.locator('h2').first()).toHaveCSS('font-family', /Newsreader/);
	await folio.getByText('Layout & appearance', { exact: true }).click();
	const block = folio.getByTestId('block-open').first();
	await expect(block.locator('[data-testid="block-illustration"]')).toBeVisible();
	await expect(block).toHaveAttribute('aria-expanded', 'false');
	await block.click();
	await expect(block).toHaveAttribute('aria-expanded', 'true');
});

test('section rail uses editorial selection and a heading add action', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const rail = page.getByTestId('outline');
	await expect(page.getByTestId('layout-form')).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
	const first = rail.getByTestId('section-card').first();
	await expect(first.getByTestId('outline-open')).toContainText('1 page');
	await expect(first.locator('.row-head')).toHaveCSS('display', 'flex');
	await expect(first).toHaveCSS('border-radius', '0px');
	const second = rail.getByTestId('section-card').nth(1);
	const firstBox = await first.boundingBox();
	const secondBox = await second.boundingBox();
	expect(secondBox!.y - (firstBox!.y + firstBox!.height)).toBeGreaterThanOrEqual(6);
	await expect(first).toHaveCSS('box-shadow', /inset/);
	await expect(first.locator('.compact-summary')).not.toContainText('block');
	const add = page.getByRole('button', { name: 'Add a section' });
	await expect(page.locator('.rail-heading').getByRole('button', { name: 'Add a section' })).toBeVisible();
	const headingBox = await page.locator('.rail-title').boundingBox();
	const addBox = await add.boundingBox();
	expect(Math.abs((headingBox!.y + headingBox!.height / 2) - (addBox!.y + addBox!.height / 2))).toBeLessThan(2);
	await add.click();
	await expect(rail.getByTestId('section-card')).toHaveCount(3);
});

test('collapsed folio headings have no extra bottom gap', async ({ page }) => {
	await page.goto(SETTINGS);
	const group = page.getByTestId('section-folio').first().locator('.folio-group').first();
	const summary = group.locator('summary').first();
	await expect(group).not.toHaveAttribute('open');
	await expect(summary).toHaveCSS('margin-bottom', '0px');
});

test('desktop keeps workspace panels within the viewport', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const surface = page.locator('.settings-sheet .surface');
	const box = await surface.boundingBox();
	expect(box!.y + box!.height).toBeLessThanOrEqual(901);
	expect(await page.evaluate(() => document.documentElement.scrollHeight)).toBeLessThanOrEqual(901);
});

test('proof zoom and view controls share a row when there is room', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const zoom = await page.getByRole('group', { name: 'Proof zoom' }).boundingBox();
	const views = await page.getByRole('group', { name: 'What this page shows' }).boundingBox();
	expect(zoom).not.toBeNull();
	expect(views).not.toBeNull();
	expect(Math.abs(zoom!.y + zoom!.height / 2 - views!.y - views!.height / 2)).toBeLessThan(2);
});

test('proof controls remain within the viewport on a narrow screen', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto(SETTINGS);
	for (const name of ['Proof zoom', 'What this page shows']) {
		const box = await page.getByRole('group', { name }).boundingBox();
		expect(box).not.toBeNull();
		expect(box!.x).toBeGreaterThanOrEqual(0);
		expect(box!.x + box!.width).toBeLessThanOrEqual(390);
	}
});

test('the proof toolbar stays quiet without the coverage summary', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const toolbar = page.getByRole('group', { name: 'What this page shows' }).locator('..');
	await expect(toolbar).toHaveCSS('border-bottom-width', '0px');
	await expect(toolbar.getByTestId('pane-fill')).toHaveCount(0);
	await expect(page.getByTestId('pane-fill')).toHaveCount(0);
	await expect(page.getByTestId('drawn-preview')).toBeVisible();
});

test('the desk bar puts the save beside the paper’s own controls', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const save = page.getByTestId('save-actions').getByRole('button', { name: 'Save changes' });
	await expect(save).toBeVisible();
	// The paper's utilities hold the right edge, and Save sits left of Delivery:
	// the reader's hand is already there after an edit, and the page is the noun
	// they came to change.
	const boxes = await page.evaluate(() => {
		const box = (selector: string) => {
			const el = document.querySelector(selector)!.getBoundingClientRect();
			return { left: el.left, right: el.right };
		};
		return {
			save: box('[data-testid="save-actions"]'),
			delivery: box('.schedule-button'),
			page: box('[data-testid="page-open"]')
		};
	});
	expect(innerWidthGap(boxes.page.right)).toBeLessThan(40);
	expect(boxes.save.right).toBeLessThanOrEqual(boxes.delivery.left + 1);
	expect(boxes.delivery.right).toBeLessThanOrEqual(boxes.page.left + 1);
	// Nothing sticks to the foot of the page: the bar is the only fixed chrome left.
	await expect(page.getByTestId('save-bar')).toHaveCount(0);
});

function innerWidthGap(right: number): number {
	return 1440 - right;
}

test('folio groups use disclosure chevrons and respect reduced motion', async ({ page }) => {
	await page.emulateMedia({ reducedMotion: 'reduce' });
	await page.goto(SETTINGS);
	const group = page.getByTestId('section-folio').first().locator('details.folio-group').first();
	const summary = group.locator(':scope > summary');
	const icon = summary.locator('svg');
	await expect(icon).toBeVisible();
	await expect(summary).toHaveCSS('user-select', 'none');
	await expect(icon).toHaveCSS('transition-duration', '0s');
	await summary.click();
	await expect(group).toHaveAttribute('open');
});

test('discard is a quiet secondary action beside the primary save', async ({ page }) => {
	await page.goto(SETTINGS);
	await page.getByText('Length and look-back', { exact: true }).first().click();
	await page.getByLabel('Section 1 title').fill('A changed title');
	const actions = page.getByTestId('save-actions');
	const discard = actions.getByRole('button', { name: /^Discard/ });
	await expect(discard).toBeVisible();
	await expect(discard).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
	await expect(actions.getByRole('button', { name: /^Save/ })).not.toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
});

test('delivery opens as a compact non-modal dropdown', async ({ page }) => {
	await page.goto(SETTINGS);
	await page.getByRole('button', { name: 'Delivery' }).click();
	const delivery = page.getByRole('dialog', { name: 'Delivery' });
	await expect(delivery).toBeVisible();
	await expect(delivery.getByRole('heading', { name: 'Delivery', exact: true })).toHaveCount(0);
	expect(await delivery.evaluate((element) => element.matches(':modal'))).toBe(false);
	await delivery.getByRole('button', { name: 'All set' }).click();
	await expect(delivery).toBeHidden();
	// The page is the other paper-level utility, so it opens the same way: a
	// compact panel in the bar, not a modal over the desk and not a group inside a
	// section's folio.
	await page.getByTestId('page-open').click();
	const setup = page.getByTestId('page-settings');
	await expect(setup).toBeVisible();
	expect(await setup.evaluate((element) => element.matches(':modal'))).toBe(false);
	await expect(setup.getByRole('group', { name: 'Paper' })).toBeVisible();
	await expect(setup.getByTestId('page-shape')).toContainText('A4');
	await setup.getByRole('button', { name: 'All set' }).click();
	await expect(setup).toBeHidden();
});

test('tablet widths keep the rail, proof and folio in the same full-width column', async ({ page }) => {
	await page.setViewportSize({ width: 756, height: 900 });
	await page.goto(SETTINGS);
	for (const selector of ['.draft', '.drawing', '.folio']) {
		const width = await page.locator(selector).first().evaluate((element) => element.getBoundingClientRect().width);
		expect(width).toBeGreaterThan(700);
	}
	expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(756);
});

test('delivery time remains readable on mobile', async ({ page }) => {
	await page.setViewportSize({ width: 390, height: 844 });
	await page.goto(SETTINGS);
	const delivery = page.getByRole('button', { name: 'Delivery' });
	await expect(delivery).toContainText('07:00');
	const fits = await delivery.evaluate((el) => el.scrollWidth <= el.clientWidth);
	expect(fits).toBe(true);
});
