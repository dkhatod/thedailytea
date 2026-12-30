import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

const PAPER = '00000000-0000-4000-8000-00000000000c';
const PATH = `/papers/${PAPER}/sources`;

async function openRow(page: Page, name: string) {
	await page.goto(PATH);
	await expect(page.locator('li.row').first()).toBeVisible();
	const row = page.locator('li.row').filter({ hasText: name }).first();
	await row.evaluate((el) => el.scrollIntoView({ block: 'center' }));
	await page.waitForTimeout(50);
	await row.locator('details.remove summary').click();
	await expect(row.locator('.remove-panel')).toBeVisible();
	return row;
}

test('remove confirmation button is hit-testable for a non-last row across groups at 1440', async ({ page }) => {
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	await page.setViewportSize({ width: 1440, height: 1000 });
	for (const name of ['Velvet Noise by Maja', 'The Verge', 'Smitten Kitchen']) {
		const row = await openRow(page, name);
		const button = row.getByRole('button', { name: 'Remove', exact: true });
		await button.scrollIntoViewIfNeeded();
		const box = await button.boundingBox();
		expect(box, name).not.toBeNull();
		const hit = await page.evaluate(({ x, y }) => {
			const el = document.elementFromPoint(x as number, y as number);
			return {
				tag: el?.tagName ?? '',
				inPanel: !!el?.closest('.remove-panel'),
				text: (el?.textContent ?? '').trim()
			};
		}, { x: box!.x + box!.width / 2, y: box!.y + box!.height / 2 });
		expect(hit.inPanel, `${name} hit ${hit.tag} ${hit.text}`).toBe(true);
		expect(hit.tag).toBe('BUTTON');
		await row.locator('details.remove summary').click();
	}
	const velvet = await openRow(page, 'Velvet Noise by Maja');
	const box = await velvet.getByRole('button', { name: 'Remove', exact: true }).boundingBox();
	expect(box).not.toBeNull();
	const posted = page.waitForRequest(
		(request) => request.method() === 'POST' && request.url().includes('/sources?/removeSource')
	);
	await page.mouse.click(box!.x + box!.width / 2, box!.y + box!.height / 2);
	expect((await posted).url()).toContain('removeSource');
});

test('remove confirmation stays above the next group and inside the viewport at 390', async ({ browser }) => {
	const ctx = await browser.newContext({
		viewport: { width: 390, height: 844 },
		hasTouch: true,
		isMobile: true
	});
	const page = await ctx.newPage();
	await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
	const row = await openRow(page, 'Velvet Noise by Maja');
	const button = row.getByRole('button', { name: 'Remove', exact: true });
	const box = await button.boundingBox();
	const panel = await row.locator('.remove-panel').boundingBox();
	expect(box).not.toBeNull();
	expect(panel).not.toBeNull();
	expect(panel!.y).toBeGreaterThanOrEqual(0);
	expect(panel!.y + panel!.height).toBeLessThanOrEqual(844);
	const hit = await page.evaluate(({ x, y }) => {
		const el = document.elementFromPoint(x as number, y as number);
		return { tag: el?.tagName ?? '', inPanel: !!el?.closest('.remove-panel') };
	}, { x: box!.x + box!.width / 2, y: box!.y + box!.height / 2 });
	expect(hit.inPanel).toBe(true);
	expect(hit.tag).toBe('BUTTON');
	await ctx.close();
});

for (const viewport of [
	{ label: '1440', width: 1440, height: 1000, mobile: false },
	{ label: '390', width: 390, height: 844, mobile: true },
	{ label: '320', width: 320, height: 568, mobile: true }
]) {
	test(`remove confirmation closes on Escape, outside click, and Cancel with focus return at ${viewport.label}`, async ({ browser }) => {
		const ctx = await browser.newContext({
			viewport: { width: viewport.width, height: viewport.height },
			hasTouch: viewport.mobile,
			isMobile: viewport.mobile
		});
		const page = await ctx.newPage();
		await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
		const row = await openRow(page, 'Smitten Kitchen');
		const details = row.locator('details.remove');
		const summary = row.locator('details.remove summary');
		const panel = row.locator('.remove-panel');
		const confirm = panel.getByRole('button', { name: 'Remove', exact: true });
		const cancel = panel.getByRole('button', { name: 'Cancel', exact: true });
		const closed = () => expect(details).toHaveJSProperty('open', false);
		const open = () => expect(details).toHaveJSProperty('open', true);

		await confirm.focus();
		await expect(confirm).toBeFocused();
		await page.keyboard.press('Escape');
		await closed();
		await expect(summary).toBeFocused();

		await summary.focus();
		await page.keyboard.press('Enter');
		await expect(panel).toBeVisible();
		await open();
		await page.keyboard.press('Escape');
		await closed();
		await expect(summary).toBeFocused();

		await summary.click();
		await expect(panel).toBeVisible();
		await row.locator('.who').click();
		await closed();

		await summary.click();
		await expect(panel).toBeVisible();
		await expect(cancel).toBeVisible();
		await cancel.click();
		await closed();
		await expect(summary).toBeFocused();

		await summary.click();
		await expect(panel).toBeVisible();
		await summary.click();
		await closed();
		await ctx.close();
	});
}
