import { expect, test, type Page } from '@playwright/test';
import { MOTION } from '../src/lib/reader/motion';

async function openReader(page: Page, baseURL: string | undefined, mode: string) {
	await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
	await page.goto('/papers/placed/editions/45', { waitUntil: 'networkidle' });
	await page.getByRole('button', { name: mode, exact: true }).click();
	await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
	await expect(page.locator('.world')).not.toHaveClass(/smooth/);
}

/** Every running transform transition, flagging the camera and desk wrappers. */
async function motionTransitions(page: Page) {
	return page.evaluate(() => document.getAnimations().filter(animation =>
		animation instanceof CSSTransition && animation.transitionProperty === 'transform'
	).map(animation => {
		const effect = animation.effect as KeyframeEffect;
		const target = effect.target as HTMLElement;
		return { motion: target.classList.contains('world') || target.classList.contains('glide'), ...effect.getTiming() };
	}));
}

async function pinchTransitions(page: Page, deltaY: number) {
	await pinchTransition(page, deltaY);
	const live = await motionTransitions(page);
	const snapshots = await page.evaluate(() => document.getAnimations()
		.filter(animation => (animation.effect as KeyframeEffect | null)?.pseudoElement?.startsWith('::view-transition-group(sheet-'))
		.map(animation => ({ motion: true, ...animation.effect!.getTiming() })));
	return [...live, ...snapshots];
}

/** Inspect the actual running transitions, not duplicated timing constants. */
async function pinchTransition(page: Page, deltaY: number) {
	return page.evaluate(async deltaY => {
		const stage = document.querySelector<HTMLElement>('.stage')!;
		const rect = stage.getBoundingClientRect();
		stage.dispatchEvent(new WheelEvent('wheel', {
			bubbles: true, cancelable: true, ctrlKey: true, deltaY,
			clientX: rect.x + rect.width / 2, clientY: rect.y + rect.height / 2
		}));
		await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
		return document.getAnimations().filter(animation =>
			animation instanceof CSSTransition && animation.transitionProperty === 'transform'
		).map(animation => {
			const effect = animation.effect as KeyframeEffect;
			return {
				camera: (effect.target as HTMLElement).classList.contains('world'),
				...effect.getTiming()
			};
		});
	}, deltaY);
}

for (const mode of ['Newspaper', 'Single page']) {
	test(`${mode}: a pinch across the gallery rung rides the slower zoom beat`, async ({ page, baseURL }) => {
		await openReader(page, baseURL, mode);
		// Chromium/WebKit use CSS transforms; Gecko uses named snapshot groups.
		const pinch = await pinchTransitions(page, 8);
		await expect(page.locator('.range')).toHaveText('All pages');
		const world = pinch.find((transition) => transition.motion);
		expect(world?.duration).toBe(MOTION.zoom);
	});

	test(`${mode}: a pinch out of the gallery takes the longer opening beat`, async ({ page, baseURL }) => {
		await openReader(page, baseURL, mode);
		await page.getByRole('button', { name: 'See all pages', exact: true }).click();
		await expect(page.locator('.range')).toHaveText('All pages');
		await page.waitForTimeout(700);
		const pinch = await pinchTransitions(page, -8);
		expect(pinch.find((transition) => transition.motion)?.duration).toBe(MOTION.zoomIn);
		await expect(page.locator('.range')).not.toHaveText('All pages');
	});

	test(`${mode}: continuous pinch leaves inherited styles, body type and page nodes alone`, async ({ page, baseURL }) => {
		await openReader(page, baseURL, mode);
		const result = await page.evaluate(async () => {
			const world = document.querySelector<HTMLElement>('.world')!;
			const stage = document.querySelector<HTMLElement>('.stage')!;
			const rect = stage.getBoundingClientRect();
			const sheets = [...world.querySelectorAll('.curated-sheet')];
			const text = world.querySelector<HTMLElement>('.curated-text')!;
			const font = getComputedStyle(text).fontSize;
			const customProperties = () => Object.fromEntries([...world.style]
				.filter(name => name.startsWith('--')).map(name => [name, world.style.getPropertyValue(name)]));
			const before = customProperties();
			let changedInheritedStyle = false;
			let rebuiltContent = false;
			const observer = new MutationObserver(records => {
				if (JSON.stringify(customProperties()) !== JSON.stringify(before)) changedInheritedStyle = true;
				if (records.some(record => record.type === 'childList')) rebuiltContent = true;
			});
			observer.observe(world, { attributes: true, childList: true, subtree: true });
			for (let i = 0; i < 12; i++) {
				stage.dispatchEvent(new WheelEvent('wheel', {
					bubbles: true, cancelable: true, ctrlKey: true, deltaY: -8,
					clientX: rect.x + rect.width / 2, clientY: rect.y + rect.height / 2
				}));
				await new Promise(resolve => requestAnimationFrame(resolve));
			}
			observer.disconnect();
			return {
				changedInheritedStyle, rebuiltContent,
				fontUnchanged: getComputedStyle(text).fontSize === font,
				sameNodes: sheets.every((sheet, index) => world.querySelectorAll('.curated-sheet')[index] === sheet)
			};
		});
		expect(result).toEqual({ changedInheritedStyle: false, rebuiltContent: false, fontUnchanged: true, sameNodes: true });
	});

	test(`${mode}: gallery labels retain their readable inverse scale`, async ({ page, baseURL }) => {
		await openReader(page, baseURL, mode);
		await page.getByRole('button', { name: 'See all pages', exact: true }).click();
		await expect(page.locator('.world')).not.toHaveClass(/smooth/);
		await expect(page.locator('.sheet-label.is-shown')).toHaveCount(5);
		const scales = await page.evaluate(() => {
			const camera = new DOMMatrixReadOnly(getComputedStyle(document.querySelector('.world')!).transform).a;
			return {
				expected: Math.min(2.4, 1 / camera),
				labels: [...document.querySelectorAll('.sheet-label.is-shown')].map(label =>
					new DOMMatrixReadOnly(getComputedStyle(label).transform).a)
			};
		});
		for (const scale of scales.labels) expect(scale).toBeCloseTo(scales.expected, 4);
	});

	test(`${mode}: reduced-motion pinch dissolves the gallery, with no geometry`, async ({ page, baseURL }) => {
		await page.emulateMedia({ reducedMotion: 'reduce' });
		await openReader(page, baseURL, mode);
		for (const delta of [8, -8]) {
			expect(await pinchTransition(page, delta)).toEqual([]);
			// The dissolve is the one thing left, so it must actually run:
			// a missing duration here reads as no motion at all.
			const fade = await page.evaluate(() => document.getAnimations()
				.filter((animation) => (animation.effect as KeyframeEffect | null)?.pseudoElement?.includes('::view-transition-'))
				.map((animation) => ({
					pseudo: (animation.effect as KeyframeEffect).pseudoElement,
					duration: animation.effect!.getTiming().duration,
					opacityOnly: (animation.effect as KeyframeEffect).getKeyframes()
						.every((frame) => frame.transform === undefined)
				})));
			expect(fade.length).toBeGreaterThan(0);
			expect(fade.every((animation) => animation.opacityOnly)).toBe(true);
			expect(fade.every((animation) => animation.duration === 240)).toBe(true);
			await expect(page.locator('.range')).toHaveText(delta > 0 ? 'All pages' : mode === 'Newspaper' ? 'P1–P2' : 'P1');
			// Rung changes consume the rest of one pinch, including under stillness.
			// These are two gestures, separated by the wheel run's 220 ms quiet time.
			await page.waitForTimeout(250);
		}
	});
}
