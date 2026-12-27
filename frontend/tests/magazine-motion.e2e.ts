import { expect, test, type Page } from '@playwright/test';

async function openMagazine(page: Page, baseURL: string | undefined) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Magazine', exact: true }).click();
	await expect(page.locator('.range')).toHaveText('P1');
	// Mode selection schedules its fit on the next frame. Let it start before
	// waiting for it to settle; otherwise a cover test races the mode change.
	await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
}

/** Observe the transition, not just its endpoint; frame budgets belong in a performance probe. */
async function observeTurn(page: Page, key: string) {
	return page.evaluate((key) => new Promise<{
		leaves: number; covers: number; animatedFrames: number; hingedFrames: number; slideFrames: number; leafAbovePage: boolean; cameraTweens: number;
	}>(resolve => {
		const result = { leaves: 0, covers: 0, animatedFrames: 0, hingedFrames: 0, slideFrames: 0, leafAbovePage: false, cameraTweens: 0 };
		const start = performance.now();
		document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
		function sample(now: number) {
			result.leaves = Math.max(result.leaves, document.querySelectorAll('.leaf').length);
			result.covers = Math.max(result.covers, document.querySelectorAll('.magazine-book .cover').length);
			if (document.querySelector('.world.smooth')) result.cameraTweens++;
			if (document.getAnimations().some(animation =>
				(animation.effect as KeyframeEffect | null)?.pseudoElement?.includes('(magazine)')
			)) result.animatedFrames++;
			if (document.getAnimations().some(animation => {
				const effect = animation.effect as KeyframeEffect | null;
				return effect?.pseudoElement?.includes('(magazine-leaf)') &&
					effect.getKeyframes().some(frame => String(frame.transform).includes('rotateY')) &&
					animation.playState === 'running';
			})) {
				result.hingedFrames++;
				const layer = (name: string) => Number(getComputedStyle(document.documentElement,
					`::view-transition-group(${name})`).zIndex);
				result.leafAbovePage ||= layer('magazine-leaf') > layer('magazine-under');
			}
			if (document.getAnimations().some(animation => {
				const effect = animation.effect as KeyframeEffect | null;
				return effect?.pseudoElement === '::view-transition-old(magazine-finished)' && animation.playState === 'running';
			})) result.slideFrames++;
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
		expect(close.hingedFrames).toBeGreaterThan(0);
		expect(close.leafAbovePage).toBe(true);
		expect(close.cameraTweens).toBe(0);
		await expect(page.locator('.range')).toHaveText('Cover');
		const open = await observeTurn(page, 'ArrowRight');
		expect(open.leaves).toBe(0);
		expect(open.animatedFrames).toBeGreaterThan(0);
		expect(open.hingedFrames).toBeGreaterThan(0);
		await expect(page.locator('.range')).toHaveText('P1');
		// WebKit can retain finished zero-duration root snapshot effects.
		// No unfinished animation or owned scene contract may remain.
		await expect.poll(() => page.evaluate(() => document.getAnimations()
			.filter(animation => animation.playState !== 'finished').length)).toBe(0);
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	});
}

for (const width of [1440, 390]) {
	test(`turning past the last page closes onto the centered cover (${width}px)`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await openMagazine(page, baseURL);
		await page.locator('.strip .tab').last().click();
		await expect(page.locator('.world')).not.toHaveClass(/smooth/);
		const close = await observeTurn(page, 'ArrowRight');
		expect(close.slideFrames).toBeGreaterThan(0);
		expect(close.hingedFrames).toBe(0);
		expect(close.cameraTweens).toBe(0);
		await expect(page.locator('.range')).toHaveText('Cover');
		const cover = await page.locator('.cover').boundingBox();
		const stage = await page.locator('.stage').boundingBox();
		expect(cover).not.toBeNull();
		expect(stage).not.toBeNull();
		expect(Math.abs(cover!.x + cover!.width / 2 - stage!.x - stage!.width / 2)).toBeLessThan(1);
		expect(Math.abs(cover!.y + cover!.height / 2 - stage!.y - stage!.height / 2)).toBeLessThan(1);
		const reopen = await observeTurn(page, 'ArrowLeft');
		expect(reopen.hingedFrames).toBeGreaterThan(0);
		await expect(page.locator('.range')).not.toHaveText('Cover');
	});
}

test('a bar-height change re-centres the cover without a window resize', async ({ page, baseURL }) => {
		await page.setViewportSize({ width: 1440, height: 900 });
		await openMagazine(page, baseURL);
		await page.locator('.strip .tab').last().click();
		await page.evaluate(() => document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', bubbles: true })));
		await expect(page.locator('.range')).toHaveText('Cover');
		await expect(page.locator('.world')).not.toHaveClass(/smooth/);

		// The bar owns its height; the camera must follow it without a window resize.
		const before = await page.evaluate(() => document.querySelector<HTMLElement>('.bar-host')!.getBoundingClientRect().height);
		expect(before).toBeGreaterThan(0);
		await page.addStyleTag({ content: '.bar-host { height: 112px !important; }' });
		await expect.poll(() => page.evaluate(() => document.querySelector<HTMLElement>('.bar-host')!.clientHeight)).toBe(112);
		await expect.poll(() => page.evaluate(() => {
			const cover = document.querySelector('.cover')!.getBoundingClientRect();
			const stage = document.querySelector('.stage')!.getBoundingClientRect();
			return Math.abs(cover.y + cover.height / 2 - stage.y - stage.height / 2);
		})).toBeLessThan(1);
	});

test('a trackpad pinch opens the pointed cover thumbnail and consumes its momentum tail', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	const thumb = page.getByRole('button', { name: /^Open P3,/ });
	const box = await thumb.boundingBox();
	await page.mouse.move(box!.x + box!.width / 2, box!.y + box!.height / 2);
	await page.keyboard.down('Control');
	for (let i = 0; i < 6; i++) await page.mouse.wheel(0, -12);
	await page.keyboard.up('Control');
	await expect(page.locator('.range')).toHaveText('P2–P3');
	await expect(page.locator('.cover-zoom')).toHaveCount(0);
	await expect(page.locator('.world')).not.toHaveClass(/is-veiled|smooth/);
	await expect(page.getByRole('button', { name: 'Open the cover' })).toBeVisible();
});

test('the snapshot cover zoom morphs the pointed thumbnail without live text scaling', async ({ page, baseURL }) => {
	// Exercise the native snapshot policy in this engine; this is not Firefox
	// rendering evidence. It proves the real named source/destination DOM.
	await page.addInitScript(() => {
		const supports = CSS.supports.bind(CSS);
		CSS.supports = ((...args: string[]) => args[0] === '-moz-appearance' ||
			(args.length === 1 ? supports(args[0]) : supports(args[0], args[1]))) as typeof CSS.supports;
	});
	await openMagazine(page, baseURL);
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	const snapshots = await page.evaluate(() => new Promise<{ frames: number; liveFrames: number }>(resolve => {
		const thumb = document.querySelector<HTMLElement>('.cover .thumb:nth-child(3)')!;
		const rect = thumb.getBoundingClientRect();
		const result = { frames: 0, liveFrames: 0 };
		const start = performance.now();
		for (let i = 0; i < 6; i++) setTimeout(() => thumb.dispatchEvent(new WheelEvent('wheel', {
			ctrlKey: true, deltaY: -12, clientX: rect.x + rect.width / 2,
			clientY: rect.y + rect.height / 2, bubbles: true, cancelable: true
		})), i * 16);
		function sample(now: number) {
			if (document.getAnimations().some(animation =>
				(animation.effect as KeyframeEffect | null)?.pseudoElement === '::view-transition-group(sheet-P3)'
			)) result.frames++;
			if (document.querySelector('.world.smooth, .cover-zoom')) result.liveFrames++;
			if (now - start < 850) requestAnimationFrame(sample);
			else resolve(result);
		}
		requestAnimationFrame(sample);
	}));
	expect(snapshots.frames).toBeGreaterThan(0);
	expect(snapshots.liveFrames).toBe(0);
	await expect(page.locator('.range')).toHaveText('P2–P3');
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-cover-zoom');
});

test('the cover zoom button returns to the last focused spread', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.getByRole('button', { name: 'P3', exact: true }).click();
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	await page.getByRole('button', { name: 'Zoom in', exact: true }).click();
	await expect(page.locator('.range')).toHaveText('P2–P3');
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
});

test('magazine gallery can be interrupted before its snapshot update commits', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.evaluate(() => {
		for (const key of ['ArrowLeft', 'ArrowRight']) {
			document.body.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true }));
		}
	});
	await expect(page.locator('.range')).toHaveText('P1');
	await expect.poll(() => page.evaluate(() => document.getAnimations()
		.filter(animation => animation.playState !== 'finished').length)).toBe(0);
	await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	await expect(page.locator('.leaf, .cover')).toHaveCount(0);
	// A toolbar return uses the same path, and input remains available under snapshots.
	await page.getByRole('button', { name: 'Open the cover' }).click();
	await expect(page.locator('.range')).toHaveText('Cover');
	await page.getByRole('button', { name: 'Return to the pages' }).click();
	await expect(page.locator('.range')).toHaveText('P1');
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
		await expect(page.locator('.range')).toHaveText('P1');
	});
}

test('ordinary backward leaves start on the current left page, not the destination right page', async ({ page, baseURL }) => {
	await openMagazine(page, baseURL);
	await page.keyboard.press('ArrowRight');
	await expect(page.locator('.range')).toHaveText('P2–P3');
	await expect(page.locator('.leaf')).toHaveCount(0);
	const pose = await page.evaluate(() => {
		document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowLeft', bubbles: true }));
		return new Promise<{ angle: number; visiblePage: string | null }>(resolve => {
			requestAnimationFrame(() => {
				const leaf = document.querySelector<HTMLElement>('.leaf')!;
				const face = [...leaf.querySelectorAll<HTMLElement>('.face')].find(el => getComputedStyle(el).visibility === 'visible');
				resolve({
					angle: Number(leaf.style.transform.match(/rotateY\(([-\d.]+)deg\)/)?.[1]),
					visiblePage: face?.querySelector('[data-sheet]')?.getAttribute('data-sheet') ?? null
				});
			});
		});
	});
	expect(pose.angle).toBeLessThan(-150);
	expect(pose.visiblePage).toBe('P2');
	await expect(page.locator('.range')).toHaveText('P1');
});
