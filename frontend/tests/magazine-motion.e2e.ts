import { expect, test, type Page } from '@playwright/test';

async function openMagazine(page: Page, baseURL: string | undefined) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Magazine', exact: true }).click();
	await expect(page.locator('.range')).toHaveText('A1');
	// Mode selection schedules its fit on the next frame. Let it start before
	// waiting for it to settle; otherwise a cover test races the mode change.
	await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
}

/** Observe the transition, not just its endpoint; frame budgets belong in a performance probe. */
async function observeTurn(page: Page, key: string) {
	return page.evaluate((key) => new Promise<{
		leaves: number; covers: number; animatedFrames: number; cameraTweens: number;
	}>(resolve => {
		const result = { leaves: 0, covers: 0, animatedFrames: 0, cameraTweens: 0 };
		const start = performance.now();
		document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
		function sample(now: number) {
			result.leaves = Math.max(result.leaves, document.querySelectorAll('.leaf').length);
			result.covers = Math.max(result.covers, document.querySelectorAll('.magazine-book .cover').length);
			if (document.querySelector('.world.smooth')) result.cameraTweens++;
			if (document.getAnimations().some(animation =>
				(animation.effect as KeyframeEffect | null)?.pseudoElement?.includes('(magazine)')
			)) result.animatedFrames++;
			if (now - start < 800) requestAnimationFrame(sample);
			else resolve(result);
		}
		requestAnimationFrame(sample);
	}), key);
}

for (const width of [1440, 390]) {
	test(`magazine gallery uses frozen cinematic snapshots, not a live leaf (${width}px)`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await openMagazine(page, baseURL);
		const close = await observeTurn(page, 'ArrowLeft');
		expect(close.leaves).toBe(0);
		expect(close.covers).toBe(1);
		expect(close.animatedFrames).toBeGreaterThan(0);
		expect(close.cameraTweens).toBe(0);
		await expect(page.locator('.range')).toHaveText('Cover');
		const open = await observeTurn(page, 'ArrowRight');
		expect(open.leaves).toBe(0);
		expect(open.animatedFrames).toBeGreaterThan(0);
		await expect(page.locator('.range')).toHaveText('A1');
		// WebKit can retain finished zero-duration root snapshot effects.
		// No unfinished animation or owned scene contract may remain.
		await expect.poll(() => page.evaluate(() => document.getAnimations()
			.filter(animation => animation.playState !== 'finished').length)).toBe(0);
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	});
}

test('magazine gallery can be interrupted before its snapshot update commits', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.evaluate(() => {
		for (const key of ['ArrowLeft', 'ArrowRight']) {
			document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
		}
	});
	await expect(page.locator('.range')).toHaveText('A1');
	await expect.poll(() => page.evaluate(() => document.getAnimations()
		.filter(animation => animation.playState !== 'finished').length)).toBe(0);
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	await expect(page.locator('.leaf, .cover')).toHaveCount(0);
	// A toolbar return uses the same path, and input remains available under snapshots.
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover');
	await page.getByRole('button', { name: 'Return to the pages' }).click();
	await expect(page.locator('.range')).toHaveText('A1');
});

for (const fallback of ['reduced motion', 'unsupported API']) {
	test(`magazine gallery has a direct, functional fallback: ${fallback}`, async ({ page, baseURL }) => {
		if (fallback === 'reduced motion') await page.emulateMedia({ reducedMotion: 'reduce' });
		else await page.addInitScript(() => { Object.defineProperty(document, 'startViewTransition', { value: undefined }); });
		await openMagazine(page, baseURL);
		const close = await observeTurn(page, 'ArrowLeft');
		expect(close.leaves).toBe(0);
		expect(close.animatedFrames).toBe(0);
		await expect(page.locator('.range')).toHaveText('Cover');
		await page.keyboard.press('ArrowRight');
		await expect(page.locator('.range')).toHaveText('A1');
	});
}

test('ordinary backward leaves start on the current left page, not the destination right page', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('A2–B1');
	await expect(page.locator('.leaf')).toHaveCount(0);
	const pose = await page.evaluate(() => {
		document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }));
		return new Promise<{ angle: number; visiblePage: string | null }>(resolve => {
			requestAnimationFrame(() => {
				const leaf = document.querySelector<HTMLElement>('.leaf')!;
				const face = [...leaf.querySelectorAll<HTMLElement>('.face')].find(el => getComputedStyle(el).visibility === 'visible');
				resolve({
					angle: Number(leaf.style.transform.match(/rotateY\(([-\d.]+)deg\)/)?.[1]),
					visiblePage: face?.querySelector('[data-page]')?.getAttribute('data-page') ?? null
				});
			});
		});
	});
	expect(pose.angle).toBeLessThan(-150);
	expect(pose.visiblePage).toBe('A2');
	await expect(page.locator('.range')).toHaveText('A1');
});
