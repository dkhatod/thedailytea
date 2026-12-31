import { expect, test, type Page } from '@playwright/test';

const EDITION = '/papers/00000000-0000-4000-8000-00000000000d/editions/1';

type Active = {
	frame: string | null;
	key: string | null;
	text: string;
	rect: { left: number; top: number; right: number; bottom: number };
	stage: { left: number; top: number; right: number; bottom: number };
	visible: boolean;
	within: boolean;
	coveredCenter: boolean;
	count: number;
	range: string | null;
	readout: string | null;
	notice: string | null;
};

async function open(page: Page, baseURL: string | undefined, viewport: { width: number; height: number }) {
	await page.setViewportSize(viewport);
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto(EDITION, { waitUntil: 'networkidle' });
	await expect(page.locator('.reader-bar')).toBeVisible();
	await expect(page.locator('.curated-sheet').first()).toBeVisible();
}

async function active(page: Page): Promise<Active> {
	return page.evaluate(() => {
		const sheet = document.querySelector('.curated-sheet:not(.is-off)') ?? document.querySelector('.curated-sheet');
		const pageEl = sheet?.querySelector('.curated-page');
		const rect = sheet?.getBoundingClientRect();
		const stage = document.querySelector('.stage')?.getBoundingClientRect();
		const left = rect ? Math.round(rect.left) : 0;
		const top = rect ? Math.round(rect.top) : 0;
		const right = rect ? Math.round(rect.right) : 0;
		const bottom = rect ? Math.round(rect.bottom) : 0;
		const stageBox = stage
			? { left: Math.round(stage.left), top: Math.round(stage.top), right: Math.round(stage.right), bottom: Math.round(stage.bottom) }
			: { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
		const centerX = (stageBox.left + stageBox.right) / 2;
		const centerY = (stageBox.top + stageBox.bottom) / 2;
		return {
			frame: pageEl?.getAttribute('data-frame') ?? null,
			key: sheet?.getAttribute('data-sheet') ?? null,
			text: (sheet?.textContent ?? '').replace(/\s+/g, ' ').trim(),
			rect: { left, top, right, bottom },
			stage: stageBox,
			visible: !!rect && bottom > stageBox.top && top < stageBox.bottom && right > 0 && left < innerWidth,
			within: !!rect && left >= stageBox.left - 0.5 && right <= stageBox.right + 0.5 && top >= stageBox.top - 0.5 && bottom <= stageBox.bottom + 0.5,
			coveredCenter: !!rect && left <= centerX && right >= centerX && top <= centerY && bottom >= centerY,
			count: document.querySelectorAll('.curated-page').length,
			range: document.querySelector('.range')?.textContent?.trim() ?? null,
			readout: document.querySelector('.readout')?.textContent?.trim() ?? null,
			notice: document.querySelector('.frame-notice')?.textContent?.trim() ?? null
		};
	});
}

async function openNewspaperOnPage(page: Page, baseURL: string | undefined, viewport: { width: number; height: number }, index: number, total: number) {
	await open(page, baseURL, viewport);
	await page.getByRole('button', { name: 'Newspaper', exact: true }).click();
	await expect(page.locator('.curated-sheet')).toHaveCount(total, { timeout: 10000 });
	await page.waitForTimeout(520);
	await page.locator('button.tab').nth(index).click();
	await page.waitForTimeout(520);
	const state = await active(page);
	expect(state.key).toBe('P' + (index + 1));
	return state;
}

async function clickZoom(page: Page, name: string) {
	const button = page.getByRole('button', { name });
	await expect(button).toBeEnabled();
	await button.click();
	await page.waitForTimeout(520);
}

const ZOOM_VIEWS = [
	{ label: 'a4', viewport: { width: 794, height: 1123 }, index: 10, total: 32, frame: 'a4-11', marker: 'a4:11:story-11' },
	{ label: 'phone', viewport: { width: 390, height: 844 }, index: 18, total: 57, frame: 'phone-19', marker: 'phone:19:story-11' }
];

for (const view of ZOOM_VIEWS) {
	test('zoom ladder keeps the current page visible and centered on ' + view.label, async ({ page, baseURL }, testInfo) => {
		await openNewspaperOnPage(page, baseURL, view.viewport, view.index, view.total);
		const start = await active(page);
		expect(start.frame).toBe(view.frame);
		expect(start.text).toContain(view.marker);
		expect(start.coveredCenter).toBe(true);

		for (let step = 1; step <= 4; step += 1) {
			await clickZoom(page, 'Zoom in');
			const state = await active(page);
			expect(state.key, 'page step ' + step).toBe('P' + (view.index + 1));
			expect(state.visible, 'visible at zoom step ' + step).toBe(true);
			expect(state.coveredCenter, 'centered at zoom step ' + step).toBe(true);
			expect(state.readout).not.toBe('Fit');
		}

		const box = await page.locator('.stage').boundingBox();
		await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
		await page.mouse.wheel(0, 1200);
		await page.waitForTimeout(420);
		const scrolled = await active(page);
		expect(scrolled.key).toBe('P' + (view.index + 1));
		expect(scrolled.coveredCenter).toBe(true);

		await clickZoom(page, 'Zoom in');
		const max = await active(page);
		await page.screenshot({ path: testInfo.outputPath('zoom-max-' + view.label + '.png') });
		expect(max.readout).toBe('240%');
		expect(max.key).toBe('P' + (view.index + 1));
		expect(max.visible).toBe(true);
		expect(max.coveredCenter).toBe(true);
		expect(await page.getByRole('button', { name: 'Zoom in' }).isEnabled()).toBe(false);

		for (let step = 1; step <= 4; step += 1) {
			await clickZoom(page, 'Zoom out');
			const state = await active(page);
			expect(state.key, 'zoom-out step ' + step).toBe('P' + (view.index + 1));
			expect(state.visible, 'zoom-out visible step ' + step).toBe(true);
			expect(state.coveredCenter, 'zoom-out centered step ' + step).toBe(true);
			expect(state.readout).not.toBe('Fit');
		}

		await clickZoom(page, 'Zoom out');
		const fit = await active(page);
		expect(fit.readout).toBe('Fit');
		expect(fit.key).toBe('P' + (view.index + 1));
		expect(fit.visible).toBe(true);
		expect(fit.within).toBe(true);

		await clickZoom(page, 'Zoom out');
		const overview = await active(page);
		await page.screenshot({ path: testInfo.outputPath('zoom-overview-' + view.label + '.png') });
		expect(overview.range).toBe('All pages');
		expect(overview.visible).toBe(true);
	});
}

test('live resize A4 to phone selects the phone frame, keeps the logical page, and back', async ({ page, baseURL }, testInfo) => {
	await openNewspaperOnPage(page, baseURL, { width: 794, height: 1123 }, 10, 32);
	const before = await active(page);
	expect(before.frame).toBe('a4-11');
	expect(before.text).toContain('a4:11:story-11');

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-19');
	await page.waitForTimeout(520);
	const phone = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-a4-to-phone.png') });
	expect(phone.frame).toBe('phone-19');
	expect(phone.key).toBe('P19');
	expect(phone.text).toContain('phone:19:story-11');
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.visible).toBe(true);
	expect(phone.notice).toBeNull();

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-11');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	expect(a4.frame).toBe('a4-11');
	expect(a4.key).toBe('P11');
	expect(a4.text).toContain('a4:11:story-11');
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();
});

test('live resize maps a multi-story phone page to A4 and a multi-story A4 page to phone', async ({ page, baseURL }, testInfo) => {
	await openNewspaperOnPage(page, baseURL, { width: 390, height: 844 }, 2, 57);
	const before = await active(page);
	expect(before.frame).toBe('phone-3');
	expect(before.text).toContain('phone:3:story-2b');
	expect(before.text).toContain('phone:3:story-2c');

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-2');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-phone-to-a4.png') });
	expect(a4.key).toBe('P2');
	expect(a4.text).toContain('a4:2:story-2b');
	expect(a4.text).toContain('a4:2:story-2c');
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-3');
	await page.waitForTimeout(520);
	const phone = await active(page);
	expect(phone.key).toBe('P3');
	expect(phone.text).toContain('phone:3:story-2b');
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.notice).toBeNull();
});

test('live resize keeps a repeated story part across an A4 to phone to A4 round-trip', async ({ page, baseURL }, testInfo) => {
	await openNewspaperOnPage(page, baseURL, { width: 794, height: 1123 }, 12, 32);
	const before = await active(page);
	expect(before.frame).toBe('a4-13');
	expect(before.text).toContain('a4:13:story-roundtrip');

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-24');
	await page.waitForTimeout(520);
	const phone = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-roundtrip-phone.png') });
	expect(phone.key).toBe('P24');
	expect(phone.text).toContain('phone:24:story-roundtrip');
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.notice).toBeNull();

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-13');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-roundtrip-a4.png') });
	expect(a4.key).toBe('P13');
	expect(a4.text).toContain('a4:13:story-roundtrip');
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();
});

test('live resize keeps the continuation story part across phone to A4 to phone', async ({ page, baseURL }, testInfo) => {
	await openNewspaperOnPage(page, baseURL, { width: 390, height: 844 }, 24, 57);
	const before = await active(page);
	expect(before.frame).toBe('phone-25');
	expect(before.text).toContain('phone:25:story-roundtrip');

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-14');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-continuation-a4.png') });
	expect(a4.key).toBe('P14');
	expect(a4.text).toContain('a4:14:story-roundtrip');
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-25');
	await page.waitForTimeout(520);
	const phone = await active(page);
	expect(phone.key).toBe('P25');
	expect(phone.text).toContain('phone:25:story-roundtrip');
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.notice).toBeNull();
});

test('live resize keeps the first repeated story part from phone to A4 and back', async ({ page, baseURL }, testInfo) => {
	await openNewspaperOnPage(page, baseURL, { width: 390, height: 844 }, 23, 57);
	const before = await active(page);
	expect(before.frame).toBe('phone-24');
	expect(before.text).toContain('phone:24:story-roundtrip');

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-13');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-phone-p24-a4.png') });
	expect(a4.key).toBe('P13');
	expect(a4.text).toContain('a4:13:story-roundtrip');
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-24');
	await page.waitForTimeout(520);
	const phone = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-phone-p24-back.png') });
	expect(phone.key).toBe('P24');
	expect(phone.text).toContain('phone:24:story-roundtrip');
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.notice).toBeNull();
});

test('live resize keeps a multi-story page exact across A4 and phone', async ({ page, baseURL }, testInfo) => {
	const markers = ['1', '2', '3', '4', '5'].map((n) => 'story-round-' + n);
	await openNewspaperOnPage(page, baseURL, { width: 794, height: 1123 }, 17, 32);
	const before = await active(page);
	expect(before.frame).toBe('a4-18');
	for (const marker of markers) expect(before.text).toContain('a4:18:' + marker);

	await page.setViewportSize({ width: 390, height: 844 });
	await expect.poll(async () => (await active(page)).frame).toBe('phone-34');
	await page.waitForTimeout(520);
	const phone = await active(page);
	await page.screenshot({ path: testInfo.outputPath('resize-multistory-phone.png') });
	expect(phone.key).toBe('P34');
	for (const marker of markers) expect(phone.text).toContain('phone:34:' + marker);
	expect(phone.readout).toBe('Fit');
	expect(phone.within).toBe(true);
	expect(phone.notice).toBeNull();

	await page.setViewportSize({ width: 794, height: 1123 });
	await expect.poll(async () => (await active(page)).frame).toBe('a4-18');
	await page.waitForTimeout(520);
	const a4 = await active(page);
	expect(a4.key).toBe('P18');
	for (const marker of markers) expect(a4.text).toContain('a4:18:' + marker);
	expect(a4.readout).toBe('Fit');
	expect(a4.within).toBe(true);
	expect(a4.notice).toBeNull();
});

test.describe('reduced motion zoom', () => {
	test.use({ reducedMotion: 'reduce' });

	test('max zoom keeps the page visible with no running transition', async ({ page, baseURL }) => {
		await openNewspaperOnPage(page, baseURL, { width: 794, height: 1123 }, 10, 32);
		for (let step = 0; step < 5; step += 1) {
			await page.getByRole('button', { name: 'Zoom in' }).click();
		}
		await page.waitForTimeout(80);
		const max = await active(page);
		expect(max.readout).toBe('240%');
		expect(max.visible).toBe(true);
		expect(max.coveredCenter).toBe(true);
		const running = await page.evaluate(() =>
			[...document.querySelectorAll('.world, .world *')].reduce(
				(count, element) => count + element.getAnimations().filter((animation) => animation.playState === 'running').length,
				0
			)
		);
		expect(running).toBe(0);
	});
});
