import { expect, test } from '@playwright/test';
import { skipEntrance } from './homepage-support';

const USERNAME = 'dgfdgfdhgfhgfghfhgfgfhh';
const VIEWPORTS = [
	{ width: 390, height: 844 },
	{ width: 320, height: 700 }
];

test.use({ isMobile: true, hasTouch: true });

test('long username keeps Home inside the viewport and both view controls tappable', async ({
	context,
	page,
	request
}, testInfo) => {
	const session = `long-username-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
	const api = `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`;
	const updated = await request.patch(`${api}/v1/me`, {
		headers: { cookie: `tdt_session=${session}` },
		data: { username: USERNAME }
	});
	expect(updated.ok()).toBe(true);
	await context.addCookies([{ name: 'tdt_session', value: session, url: 'http://localhost:4173' }]);
	await page.route('**/api/appearance/prefs', (route) =>
		route.fulfill({
			json: {
				user_id: 'test-user',
				write_token: 'appearance-test-token',
				saved: true,
				preferences: { time_preference: 'night' }
			}
		})
	);
	await page.goto('/home');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	await skipEntrance(page);
	const greeting = page.locator('h1.greeting');
	await expect(greeting).toContainText(USERNAME);
	const covers = page.getByRole('button', { name: 'Covers', exact: true });
	const list = page.getByRole('button', { name: 'List', exact: true });
	const failures: string[] = [];

	for (const viewport of VIEWPORTS) {
		await page.setViewportSize(viewport);
		await expect(greeting).toBeVisible();
		const label = `${viewport.width}x${viewport.height}`;
		const metrics = await page.evaluate(() => {
			const root = document.documentElement;
			const box = (selector: string) => {
				const element = document.querySelector(selector);
				if (!element) return null;
				const rect = element.getBoundingClientRect();
				return { left: rect.left, right: rect.right, top: rect.top, bottom: rect.bottom, width: rect.width, height: rect.height };
			};
			const hit = (selector: string) => {
				const element = document.querySelector(selector);
				if (!element) return false;
				const rect = element.getBoundingClientRect();
				const target = document.elementFromPoint(rect.left + rect.width / 2, rect.top + rect.height / 2);
				return !!target && (target === element || element.contains(target));
			};
			const overflowing = [...document.querySelectorAll('body *')]
				.filter((element) => {
					const rect = element.getBoundingClientRect();
					return !element.closest('.backdrop') && rect.width > 0 && rect.height > 0 && (rect.right > root.clientWidth + 0.5 || rect.left < -0.5);
				})
				.map((element) => {
					const rect = element.getBoundingClientRect();
					return { tag: element.tagName.toLowerCase(), cls: typeof element.className === 'string' ? element.className : '', left: Number(rect.left.toFixed(1)), right: Number(rect.right.toFixed(1)) };
				})
				.slice(0, 20);
			return {
				overflowing,
				scrollWidth: root.scrollWidth,
				clientWidth: root.clientWidth,
				innerWidth: window.innerWidth,
				visualWidth: window.visualViewport?.width ?? window.innerWidth,
				greeting: box('h1.greeting'),
				seg: box('.seg'),
				covers: box('.seg button:nth-child(1)'),
				list: box('.seg button:nth-child(2)'),
				coversHit: hit('.seg button:nth-child(1)'),
				listHit: hit('.seg button:nth-child(2)')
			};
		});
		if (metrics.scrollWidth > metrics.clientWidth) {
			failures.push(`${label}: document scrollWidth ${metrics.scrollWidth} > clientWidth ${metrics.clientWidth}; overflowing ${JSON.stringify(metrics.overflowing)}`);
		}
		if (metrics.innerWidth > metrics.clientWidth) {
			failures.push(`${label}: innerWidth ${metrics.innerWidth} > clientWidth ${metrics.clientWidth}`);
		}
		if (Math.round(metrics.visualWidth) !== viewport.width) {
			failures.push(`${label}: visualViewport width ${metrics.visualWidth} != ${viewport.width}`);
		}
		if (!metrics.greeting) failures.push(`${label}: greeting missing`);
		else if (metrics.greeting.left < -0.5 || metrics.greeting.right > viewport.width + 0.5) {
			failures.push(`${label}: greeting outside viewport (${metrics.greeting.left.toFixed(1)}..${metrics.greeting.right.toFixed(1)} of ${viewport.width})`);
		}
		if (!metrics.seg) failures.push(`${label}: view toggle missing`);
		else if (metrics.seg.left < -0.5 || metrics.seg.right > viewport.width + 0.5) {
			failures.push(`${label}: view toggle outside viewport (${metrics.seg.left.toFixed(1)}..${metrics.seg.right.toFixed(1)} of ${viewport.width})`);
		}
		for (const [name, rect, hit] of [
			['Covers', metrics.covers, metrics.coversHit],
			['List', metrics.list, metrics.listHit]
		] as const) {
			if (!rect) failures.push(`${label}: ${name} button missing`);
			else if (rect.left < -0.5 || rect.right > viewport.width + 0.5) {
				failures.push(`${label}: ${name} button outside viewport (${rect.left.toFixed(1)}..${rect.right.toFixed(1)} of ${viewport.width})`);
			}
			if (!hit) failures.push(`${label}: ${name} button not hit-testable at center`);
		}

		await list.click();
		await expect(list).toHaveAttribute('aria-pressed', 'true');
		await expect(page.locator('.list')).toBeVisible();
		await covers.click();
		await expect(covers).toHaveAttribute('aria-pressed', 'true');
		await expect(page.locator('.hero')).toBeVisible();
		await expect(greeting).toBeVisible();
	}
	expect(failures, failures.join('\n')).toEqual([]);
});

