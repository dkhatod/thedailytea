import { expect, test, type Page } from '@playwright/test';

async function magazine(page: Page, baseURL: string | undefined) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: 'Magazine', exact: true }).click();
	await expect(page.locator('.range')).toHaveText('A1');
	await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
}

/** Pause the real native images after the scene has installed its choreography. */
async function pauseNextScene(page: Page) {
	await page.evaluate(() => {
		const native = document.startViewTransition.bind(document);
		document.documentElement.dataset.sceneSkips = '0';
		document.startViewTransition = ((update: () => Promise<void>) => {
			delete document.documentElement.dataset.scenePaused;
			const transition = native(update);
			const skip = transition.skipTransition.bind(transition);
			transition.skipTransition = () => {
				document.documentElement.dataset.sceneSkips = String(Number(document.documentElement.dataset.sceneSkips) + 1);
				skip();
			};
			void transition.ready.then(() => requestAnimationFrame(() => {
				for (const animation of document.getAnimations()) {
					if ((animation.effect as KeyframeEffect | null)?.pseudoElement) animation.pause();
				}
				document.documentElement.dataset.scenePaused = '';
			}));
			return transition;
		}) as typeof document.startViewTransition;
	});
}

for (const width of [1440, 390]) {
	test(`cover fully closes before its centering flight (${width}px)`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await magazine(page, baseURL);
		await pauseNextScene(page);
		await page.keyboard.press('ArrowLeft');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		const frames = await page.evaluate(() => document.getAnimations().map(animation => {
			const effect = animation.effect as KeyframeEffect;
			return { pseudo: effect.pseudoElement, frames: effect.getKeyframes() };
		}));
		const geometry = frames.find(animation => animation.pseudo === '::view-transition-group(magazine-leaf)' && animation.frames.length > 3);
		expect(geometry, 'a separate centering beat must replace the simultaneous native geometry tween').toBeDefined();
		// DOMRect dimensions are prototype getters, not enumerable own fields.
		// A spread copy silently produced invalid middle keyframes.
		for (const frame of geometry!.frames) {
			expect(frame.width).toBeDefined();
			expect(frame.height).toBeDefined();
			expect(frame.transform).toBeDefined();
			expect(`${frame.width} ${frame.height} ${frame.transform}`).not.toMatch(/undefined|NaN/);
		}
		const hold = geometry!.frames.find(frame => frame.offset === 0.72)!;
		const closed = geometry!.frames.find(frame => frame.offset === 0.64)!;
		expect(hold.transform).toBe(closed.transform);
		const reveal = frames.find(animation => animation.pseudo === '::view-transition-new(magazine-leaf)')!;
		expect(reveal.frames.find(frame => frame.offset === 0.64)?.transform).toContain('rotateY(0deg)');
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		const cover = await page.locator('.cover').boundingBox();
		expect(Math.abs(cover!.x + cover!.width / 2 - width / 2)).toBeLessThan(1);
	});

	test(`finished magazine slides aside above the cover, then the cover centers (${width}px)`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await magazine(page, baseURL);
		await page.locator('.strip .tab').last().click();
		await expect(page.locator('.world')).not.toHaveClass(/smooth/);
		await pauseNextScene(page);
		await page.keyboard.press('ArrowRight');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		const motion = await page.evaluate(() => {
			const effects = document.getAnimations().map(a => a.effect as KeyframeEffect);
			const exit = effects.find(e => e.pseudoElement === '::view-transition-old(magazine-finished)');
			return {
				exit: exit?.getKeyframes(),
				above: Number(getComputedStyle(document.documentElement, '::view-transition-group(magazine-finished)').zIndex) >
					Number(getComputedStyle(document.documentElement, '::view-transition-group(magazine-leaf)').zIndex),
				live: !!document.querySelector('.world.smooth, .leaf')
			};
		});
		expect(motion.exit, 'the outgoing frozen book, not the whole desk, must slide away').toBeDefined();
		expect(motion.exit!.some(frame => String(frame.transform).includes('rotate(7deg)'))).toBe(true);
		expect(motion.above).toBe(true);
		expect(motion.live).toBe(false);
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		await expect(page.locator('.range')).toHaveText('Cover');
	});
}

for (const width of [1440, 390]) for (const dir of [-1, 1] as const) {
	test(`gallery opening keeps both faces on the same stationary spine (${width}px, ${dir})`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await magazine(page, baseURL);
		await page.keyboard.press('ArrowLeft');
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		await pauseNextScene(page);
		await page.keyboard.press(dir > 0 ? 'ArrowRight' : 'ArrowLeft');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		const poses = await page.evaluate(({ dir, width }) => {
			const root = document.documentElement;
			const under = document.querySelector(`.book-page.${width === 390 || dir > 0 ? 'right' : 'left'}`)!.getBoundingClientRect();
			return [0.4, 0.8].map(progress => {
				for (const animation of document.getAnimations()) {
					if ((animation.effect as KeyframeEffect | null)?.pseudoElement) {
						animation.currentTime = Number(animation.effect!.getTiming().duration) * progress;
					}
				}
				const group = getComputedStyle(root, '::view-transition-group(magazine-leaf)');
				const matrix = new DOMMatrixReadOnly(group.transform);
				const w = parseFloat(group.width) * matrix.a;
				// A screen-space group has no scale or moving transform origin.
				const hinge = matrix.e + (width !== 390 && (dir > 0) === (progress > 0.62) ? w : 0);
				const expected = width === 390 ? under.left : dir > 0 ? under.left : under.right;
				const face = progress < 0.62 ? 'old' : 'new';
				return { hinge, expected, scale: matrix.a,
					opacity: Number(getComputedStyle(root, `::view-transition-${face}(magazine-leaf)`).opacity) };
			});
		}, { dir, width });
		for (const pose of poses) {
			expect(pose.scale).toBe(1);
			expect(pose.hinge).toBeCloseTo(pose.expected, 0);
			expect(pose.opacity, 'a paper face must remain opaque until the edge-on handoff').toBe(1);
		}
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
	});
}

for (const dir of [-1, 1] as const) {
	test(`a completed close leaves no filled animations to corrupt reopening (${dir})`, async ({ page, baseURL }) => {
		await magazine(page, baseURL);
		if (dir > 0) {
			await page.locator('.strip .tab').last().click();
			await expect(page.locator('.world')).not.toHaveClass(/smooth/);
		}
		await pauseNextScene(page);
		await page.keyboard.press(dir < 0 ? 'ArrowLeft' : 'ArrowRight');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		const retained = () => page.evaluate(() => document.getAnimations().filter(animation =>
			(animation.effect as KeyframeEffect | null)?.pseudoElement?.includes('magazine')).length);
		expect(await retained(), 'filled WAAPI effects must not survive their snapshot scene').toBe(0);
		await page.keyboard.press(dir < 0 ? 'ArrowRight' : 'ArrowLeft');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		// Fresh input cancels this scene; cancellation must release its effects too.
		await page.keyboard.press('Escape');
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		expect(await retained()).toBe(0);
	});
}

for (const dir of [-1, 1] as const) {
	test(`a trackpad turn tail cannot skip the boundary choreography (${dir})`, async ({ page, baseURL }) => {
		await magazine(page, baseURL);
		if (dir > 0) {
			await page.locator('.strip .tab').last().click();
			await expect(page.locator('.world')).not.toHaveClass(/smooth/);
		}
		await pauseNextScene(page);
		const wheel = (amount: number) => page.evaluate(({ dir, amount }) => {
			document.querySelector('.stage')!.dispatchEvent(new WheelEvent('wheel', {
				deltaX: dir * amount, deltaY: 0, bubbles: true, cancelable: true
			}));
		}, { dir, amount });
		await wheel(120);
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		for (let i = 0; i < 4; i++) await wheel(18);
		await expect(page.locator('html')).toHaveAttribute('data-scene-skips', '0');
		await expect(page.locator('html')).toHaveAttribute('data-vt-magazine', dir < 0 ? 'close-back' : 'close-forward');
		await expect(page.locator('.range')).toHaveText('Cover');
		// Quiet makes a fresh run eligible to interrupt; the scene is still paused.
		await page.waitForTimeout(250);
		await wheel(120);
		await expect(page.locator('html')).toHaveAttribute('data-scene-skips', '1');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		await expect(page.locator('.range')).not.toHaveText('Cover');
	});
}

for (const width of [1440, 390]) for (const input of ['click', 'pinch'] as const) {
	test(`${input} opens a cover thumbnail as one immediate native geometry flight (${width}px)`, async ({ page, baseURL }) => {
		await page.setViewportSize({ width, height: 900 });
		await magazine(page, baseURL);
		await page.getByRole('button', { name: 'Open the cover' }).click();
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-magazine');
		await pauseNextScene(page);
		const thumb = page.getByRole('button', { name: /^Open B1,/ });
		const before = await thumb.locator('.thumb-frame').boundingBox();
		if (input === 'click') await thumb.click();
		else await page.evaluate(({ x, y }) => {
			document.querySelector('.stage')!.dispatchEvent(new WheelEvent('wheel', {
				ctrlKey: true, deltaY: -30, clientX: x, clientY: y, bubbles: true, cancelable: true
			}));
		}, { x: before!.x + before!.width / 2, y: before!.y + before!.height / 2 });
		await expect(page.locator('html')).toHaveAttribute('data-vt-cover-zoom');
		await expect(page.locator('html')).toHaveAttribute('data-scene-paused');
		const flight = await page.evaluate(() => document.getAnimations().map(animation => ({
			effect: animation.effect as KeyframeEffect, duration: animation.effect!.getTiming().duration
		})).filter(({ effect }) => effect.pseudoElement === '::view-transition-group(sheet-B1)')
			.map(({ effect, duration }) => ({ frames: effect.getKeyframes().map(frame => ({ ...frame,
				screenWidth: parseFloat(String(frame.width)) * Math.hypot(new DOMMatrixReadOnly(String(frame.transform)).a, new DOMMatrixReadOnly(String(frame.transform)).b)
			})), duration, oldFadeMs: document.getAnimations().find(a => (a.effect as KeyframeEffect)?.pseudoElement === '::view-transition-old(sheet-B1)')?.effect?.getTiming().duration,
				aboveDesk: Number(getComputedStyle(document.documentElement, '::view-transition-group(sheet-B1)').zIndex) >
				Number(getComputedStyle(document.documentElement, '::view-transition-group(magazine)').zIndex) })));
		expect(flight).toHaveLength(1);
		expect(flight[0].duration).toBe(600);
		expect(flight[0].oldFadeMs, 'the low-resolution miniature must hand off early, not ghost over readable text for the entire flight').toBe(120);
		expect(flight[0].aboveDesk, 'the moving page images must not disappear behind the desk snapshot').toBe(true);
		expect(flight[0].frames[0].screenWidth).toBeCloseTo(before!.width, 0);
		expect(flight[0].frames.at(-1)!.screenWidth).toBeGreaterThan(before!.width * 2);
		await expect(page.locator('.cover-zoom, .world.smooth, .world.is-veiled')).toHaveCount(0);
		await page.evaluate(() => document.getAnimations().forEach(animation => animation.finish()));
		await expect(page.locator('html')).not.toHaveAttribute('data-vt-cover-zoom');
		await expect(page.locator('.range')).toHaveText(width === 390 ? 'B1' : 'A2–B1');
	});
}
