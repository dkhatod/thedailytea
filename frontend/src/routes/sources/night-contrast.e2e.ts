import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';

async function night(page: Page) {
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
}

async function ratios(page: Page, selectors: Record<string, string>) {
	return await page.evaluate((selectors) => {
		const parse = (value: string): [number, number, number, number] => {
			const start = value.indexOf('(');
			const end = value.indexOf(')');
			if (start < 0 || end < 0) return [255, 255, 255, 1];
			const parts = value
				.slice(start + 1, end)
				.split(/[ ,/]+/)
				.filter(Boolean)
				.map(Number);
			return [parts[0] ?? 0, parts[1] ?? 0, parts[2] ?? 0, parts[3] ?? 1];
		};
		const background = (el: Element | null): [number, number, number] => {
			for (let node = el; node; node = node.parentElement) {
				const color = parse(getComputedStyle(node).backgroundColor);
				if (color[3] > 0.01) return [color[0], color[1], color[2]];
			}
			return [255, 255, 255];
		};
		const lum = (rgb: number[]) => {
			const f = rgb.map((v) => {
				v /= 255;
				return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
			});
			return 0.2126 * f[0]! + 0.7152 * f[1]! + 0.0722 * f[2]!;
		};
		const out: Record<string, number> = {};
		for (const [name, selector] of Object.entries(selectors)) {
			const el = document.querySelector(selector);
			if (!el) {
				out[name] = -1;
				continue;
			}
			const fg = parse(getComputedStyle(el).color).slice(0, 3);
			const bg = background(el);
			const a = lum(fg);
			const b = lum(bg);
			out[name] = Number(((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)).toFixed(2));
		}
		return out;
	}, selectors);
}

test.beforeEach(async ({ context, request }) => {
	await request.post(FAKE_API + '/__reset');
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
});

test('/sources night copy and links meet 4.5:1', async ({ page }) => {
	await night(page);
	await page.goto('/sources');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	const measured = await ratios(page, {
		where: '.where',
		settings: '.where a',
		readIt: '.btn.ghost',
		logout: '.logout .link'
	});
	for (const [name, ratio] of Object.entries(measured)) {
		expect(ratio, name).toBeGreaterThanOrEqual(4.5);
	}
});

test('/onboarding night Sources heading and count meet 4.5:1', async ({ page }) => {
	await night(page);
	await page.goto('/onboarding');
	await expect(page.locator('body')).toHaveAttribute('data-time', 'night');
	const measured = await ratios(page, {
		heading: '#sources',
		count: '.sm-count'
	});
	for (const [name, ratio] of Object.entries(measured)) {
		expect(ratio, name).toBeGreaterThanOrEqual(4.5);
	}
});
