import { expect, test } from '@playwright/test';

for (const mode of ['Newspaper', 'Single page']) {
	for (const reduced of [false, true]) {
		test(`${mode}: native gallery scenes survive pinch tails (${reduced ? 'reduced' : 'full'} motion)`, async ({ page, baseURL }) => {
			// Exercise the Gecko policy with real native snapshots in every
			// available engine. This is not a claim of Firefox frame pacing.
			await page.addInitScript(() => {
				const supports = CSS.supports.bind(CSS);
				CSS.supports = ((property: string, value?: string) =>
					property === '-moz-appearance' ? true :
					value === undefined ? supports(property) : supports(property, value)) as typeof CSS.supports;
			});
			await page.emulateMedia({ reducedMotion: reduced ? 'reduce' : 'no-preference' });
			await page.context().addCookies([{ name: 'tdt_session', value: 'x', url: baseURL! }]);
			await page.goto('/papers/placed/editions/45', { waitUntil: 'networkidle' });
			await page.getByRole('button', { name: mode, exact: true }).click();
			await expect(page.locator('.world')).not.toHaveClass(/smooth/);

			const results = await page.evaluate(async () => {
				const records: { skipped: boolean; ready: boolean; finished: Promise<void> }[] = [];
				const original = document.startViewTransition.bind(document);
				document.startViewTransition = ((update: ViewTransitionUpdateCallback) => {
					const transition = original(update);
					const record = { skipped: false, ready: false, finished: transition.finished };
					records.push(record);
					const skip = transition.skipTransition.bind(transition);
					transition.skipTransition = () => { record.skipped = true; skip(); };
					void transition.ready.then(() => { record.ready = true; }).catch(() => {});
					return transition;
				}) as typeof document.startViewTransition;
				const stage = document.querySelector<HTMLElement>('.stage')!;
				const pause = (ms: number) => new Promise(resolve => setTimeout(resolve, ms));
				const pinch = (deltaY: number, x: number, y: number) => stage.dispatchEvent(new WheelEvent('wheel', {
					bubbles: true, cancelable: true, ctrlKey: true, deltaY, clientX: x, clientY: y
				}));
				const stageRect = stage.getBoundingClientRect();
				for (let i = 0; i < 4; i++) {
					pinch(8, stageRect.x + stageRect.width / 2, stageRect.y + stageRect.height / 2);
					await pause(16);
				}
				await Promise.all(records.map(record => record.finished));
				const gallery = document.querySelector('.range')!.textContent;
				// End the first gesture before opening an actual thumbnail. A
				// viewport-centred pinch can hit empty desk and miss jumpTo entirely.
				await pause(250);
				const sheet = document.querySelector<HTMLElement>('.curated-sheet')!.getBoundingClientRect();
				for (let i = 0; i < 4; i++) {
					pinch(-8, sheet.x + sheet.width / 2, sheet.y + sheet.height / 2);
					await pause(16);
				}
				await Promise.all(records.map(record => record.finished));
				return {
					gallery,
					records: records.map(({ skipped, ready }) => ({ skipped, ready })),
					clean: ['--vt-duration', '--vt-ease', '--vt-fade'].every(name =>
						!document.documentElement.style.getPropertyValue(name)) &&
						!document.documentElement.hasAttribute('data-vt-reduce')
				};
			});
			expect(results.gallery).toBe('All pages');
			expect(results.records).toEqual([{ skipped: false, ready: true }, { skipped: false, ready: true }]);
			expect(results.clean).toBe(true);
			await expect(page.locator('.range')).toHaveText(mode === 'Newspaper' ? 'P1–P2' : 'P1');
		});
	}
}
