import { expect, test, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { mockWeather } from './homepage-support';

const after = resolve('../harness-local/scratch/masthead-after');

async function assertMasthead(page: Page, time: 'day' | 'night') {
	const mastbar = page.locator('.mastbar');
	await expect(mastbar).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
	await expect(mastbar).toHaveCSS('background-image', 'none');
	for (const property of ['box-shadow', 'text-shadow', 'filter', 'backdrop-filter']) {
		await expect(mastbar).toHaveCSS(property, 'none');
	}
	const ink = time === 'night' ? 'rgb(244, 232, 207)' : 'rgb(42, 26, 16)';
	await expect(mastbar.locator('.brand')).toHaveCSS('color', ink);
	await expect(mastbar.locator('.thick')).toBeVisible();
}

for (const time of ['night', 'day'] as const) {
	for (const path of ['/home', '/archive', '/profile', '/sources']) {
		for (const width of [375, 768, 1280]) {
			test(`${time} masthead ${path} at ${width}`, async ({ page, context, request, baseURL }, testInfo) => {
				await page.setViewportSize({ width, height: 800 });
				await page.emulateMedia({ reducedMotion: 'reduce' });
				const session = `masthead-capture-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
				const response = await request.put(`http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`, {
					headers: { cookie: `tdt_session=${session}`, 'x-appearance-token': `appearance-${session}` },
					data: { time_preference: time }
				});
				expect(response.ok()).toBe(true);
				await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
				await context.addInitScript((value) => {
					const cached = JSON.stringify({ version: 1, value });
					localStorage.setItem('dailytea-appearance-last-v1', cached);
					localStorage.setItem('dailytea-appearance-v1:a', cached);
				}, time);
				await mockWeather(page);
				await page.goto(path);
				await expect(page.locator('body')).toHaveAttribute('data-time', time);
				if (path === '/home') {
					await expect(page.locator('.greeting')).toContainText('Good ');
					await expect(page.locator('.homepage-content')).not.toHaveAttribute('inert', '');
				}
				await expect(page.locator('.mastbar .brand')).toBeVisible();
				await page.evaluate(() => document.fonts.ready);
				const name = `${path.slice(1)}-${width}`;
				if (time === 'night') {
					mkdirSync(after, { recursive: true });
					await page.screenshot({ path: `${after}/${name}-normal.png`, animations: 'disabled' });
				}
				await assertMasthead(page, time);
				const scroll = await page.evaluate(async () => {
					window.scrollTo(0, 400);
					await new Promise<void>((done) => requestAnimationFrame(() => requestAnimationFrame(() => done())));
					return { scrollY: window.scrollY, scrollHeight: document.documentElement.scrollHeight, innerHeight: window.innerHeight };
				});
				if (time === 'night') {
					await page.screenshot({ path: `${after}/${name}-scrolled.png`, animations: 'disabled' });
					writeFileSync(`${after}/${name}-scroll.json`, JSON.stringify(scroll, null, 2) + '\n');
				}
				await assertMasthead(page, time);
			});
		}
	}
}
