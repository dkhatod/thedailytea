import { test, expect } from '@playwright/test';

const SETTINGS = '/papers/00000000-0000-4000-8000-000000000007/settings';

test.beforeEach(async ({ context }) => {
	const port = process.env.WORKSPACE_TEST_PORT ?? '4173';
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: `http://localhost:${port}` }]);
});

test('folio width can be changed by keyboard and restored on reload', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const divider = page.getByRole('separator', { name: 'Resize section editor' });
	const folio = page.getByTestId('section-folio').first();
	const before = (await folio.boundingBox())!.width;
	await divider.focus();
	await page.keyboard.press('ArrowLeft');
	const after = (await folio.boundingBox())!.width;
	expect(after).toBeGreaterThan(before);
	await page.reload();
	await expect.poll(async () => (await folio.boundingBox())!.width).toBeCloseTo(after, 0);
});

test('folio divider can be dragged', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	const before = (await folio.boundingBox())!.width;
	const divider = (await page.getByRole('separator', { name: 'Resize section editor' }).boundingBox())!;
	await page.mouse.move(divider.x + divider.width / 2, divider.y + 80);
	await page.mouse.down();
	await page.mouse.move(divider.x - 80, divider.y + 80, { steps: 5 });
	await page.mouse.up();
	expect((await folio.boundingBox())!.width).toBeGreaterThan(before + 50);
});

test('proof zoom and fit are available and zoom persists', async ({ page }) => {
	await page.setViewportSize({ width: 1440, height: 900 });
	await page.goto(SETTINGS);
	const zoom = page.getByTestId('proof-zoom-value');
	await expect(zoom).toContainText('Fit');
	const sheet = page.getByTestId('drawn-sheet').locator('.scaler');
	await expect(sheet).toBeVisible();
	const sheetBox = (await sheet.boundingBox())!;
	// No bar covers the foot of the desk any more: the whole sheet is in view.
	const viewport = page.viewportSize()!;
	expect(sheetBox.y + sheetBox.height).toBeLessThanOrEqual(viewport.height + 1);
	const before = await zoom.textContent();
	await page.getByRole('button', { name: 'Zoom in' }).click();
	const after = await zoom.textContent();
	expect(after).not.toBe(before);
	await page.reload();
	await expect(zoom).toHaveText(after!);
	await page.getByRole('button', { name: 'Fit page' }).click();
	await expect(zoom).toContainText('Fit');
});

test('folio groups collapse independently and show max length as a text field', async ({ page }) => {
	await page.goto(SETTINGS);
	const folio = page.getByTestId('section-folio').first();
	const sourceGroup = folio.locator('details').filter({ has: page.getByText('Source selection', { exact: true }) }).first();
	const quantityGroup = folio.locator('details').filter({ has: page.getByText('Length and look-back', { exact: true }) }).first();
	const layoutGroup = folio.locator('details').filter({ has: page.getByText('Layout & appearance', { exact: true }) }).first();
	await expect(sourceGroup).not.toHaveAttribute('open');
	await expect(quantityGroup).not.toHaveAttribute('open');
	await quantityGroup.locator(':scope > summary').click();
	await expect(folio.getByLabel('Section 1 max length in pages')).toHaveAttribute('type', 'text');
	await sourceGroup.locator(':scope > summary').click();
	await expect(sourceGroup).toHaveAttribute('open');
	await expect(quantityGroup).toHaveAttribute('open');
	await layoutGroup.locator(':scope > summary').click();
	await expect(layoutGroup).toHaveAttribute('open');
	await sourceGroup.locator(':scope > summary').click();
	await expect(sourceGroup).not.toHaveAttribute('open');
	await expect(quantityGroup).toHaveAttribute('open');
});

test('requested preview copy is absent', async ({ page }) => {
	await page.goto(SETTINGS);
	await expect(page.getByText('The drawing updates as you change the draft. Nothing is saved until you save.')).toHaveCount(0);
	await expect(page.getByTestId('pane-fill')).toHaveCount(0);
});
