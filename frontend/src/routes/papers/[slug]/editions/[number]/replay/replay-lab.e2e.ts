import { expect, test, chromium } from '@playwright/test';
import { createServer } from 'node:http';
import { spawn, type ChildProcess } from 'node:child_process';
import type { AddressInfo } from 'node:net';

const PROFILE = '00000000-0000-4000-8000-000000000001';
const EDITION_ID = '10000000-0000-4000-8000-000000000003';
const ORIGIN = 'http://localhost:4194';

const CHECK_NAMES = [
	'recipe',
	'recipe_digest',
	'engine',
	'style',
	'presentation',
	'inputs',
	'sections',
	'materials',
	'picture_facts',
	'strategy',
	'proposal',
	'plan',
	'wire',
	'manifest',
	'assets',
	'inclusions',
	'shipped'
];
const STAGE_NAMES = ['inputs', 'compose', 'fit', 'artifacts', 'verify'];

const LAB_TEXT_SELECTORS = [
	'.replay-lab',
	'.replay-lab h1',
	'.lab-nav a',
	'.eyebrow',
	'.lab-edition',
	'.lab-lede',
	'.run-button',
	'.run-note',
	'.card-title',
	'.card-status strong',
	'.fact dt',
	'.fact dd',
	'.card-scope',
	'.reason-label',
	'.reason-params',
	'.receipt-details summary',
	'.subhead',
	'.step-list li',
	'.step-state',
	'.compare-title',
	'.compare-table caption',
	'.compare-table thead th',
	'.compare-table tbody th',
	'.compare-table td',
	'.group-row th',
	'.lab-limits h2',
	'.lab-limits li'
];

interface LabContrastRow {
	selector: string;
	text: string;
	color: string;
	background: string;
	ratio: number;
	threshold: number;
}

async function labContrastRows(page: import('@playwright/test').Page): Promise<LabContrastRow[]> {
	return page.evaluate((selectors) => {
		const parseColor = (value: string): [number, number, number, number] | null => {
			const match = /rgba?\(([^)]+)\)/.exec(value);
			if (!match) return null;
			const parts = match[1]
				.split(/[\s,/]+/)
				.filter(Boolean)
				.map(Number);
			if (parts.length < 3 || parts.slice(0, 3).some(Number.isNaN)) return null;
			return [parts[0], parts[1], parts[2], parts.length > 3 ? parts[3] : 1];
		};
		const linear = (channel: number) => {
			const value = channel / 255;
			return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
		};
		const luminance = (rgb: [number, number, number, number]) =>
			0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2]);
		const contrast = (
			foreground: [number, number, number, number],
			background: [number, number, number, number]
		) => {
			const first = luminance(foreground);
			const second = luminance(background);
			return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
		};
		const rows: LabContrastRow[] = [];
		for (const selector of selectors) {
			const element = document.querySelector(selector);
			if (!element) continue;
			const style = getComputedStyle(element);
			const rect = element.getBoundingClientRect();
			if (
				style.display === 'none' ||
				style.visibility === 'hidden' ||
				rect.width === 0 ||
				rect.height === 0
			) {
				continue;
			}
			let background = 'rgb(255, 255, 255)';
			for (let node: Element | null = element; node; node = node.parentElement) {
				const value = getComputedStyle(node).backgroundColor;
				const parsed = parseColor(value);
				if (parsed && parsed[3] > 0) {
					background = value;
					break;
				}
			}
			const foreground = parseColor(style.color);
			const behind = parseColor(background);
			if (!foreground || !behind) continue;
			const fontSize = parseFloat(style.fontSize);
			const fontWeight = parseInt(style.fontWeight, 10) || 400;
			const large = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
			rows.push({
				selector,
				text: (element.textContent ?? '').trim().slice(0, 60),
				color: style.color,
				background,
				ratio: Number(contrast(foreground, behind).toFixed(2)),
				threshold: large ? 3 : 4.5
			});
		}
		return rows;
	}, LAB_TEXT_SELECTORS);
}

function receipt(level: 'render' | 'recipe') {
	return {
		receipt_version: 1,
		level,
		status: 'match',
		complete: true,
		scope: {
			selection_ran: level === 'recipe',
			ranking_ran: level === 'recipe',
			layout_ran: level === 'recipe' ? 'replay' : 'none'
		},
		identity_digest: 'sha256:0123456789abcdef0123456789abcdef',
		recipe_recorded: true,
		checks: CHECK_NAMES.map((name) => ({ name, state: 'skipped' })),
		stages: STAGE_NAMES.map((name) => ({ name, state: 'skipped' })),
		reasons: level === 'render' ? [{ kind: 'replay', code: 'scope_render_only' }] : []
	};
}

const requests: string[] = [];
const api = createServer((req, res) => {
	const url = new URL(req.url ?? '/', 'http://localhost');
	requests.push(url.pathname + url.search);
	res.setHeader('content-type', 'application/json');
	if (url.pathname === `/v1/papers/${PROFILE}/editions/by-number/3`) {
		const edition = {
			id: EDITION_ID,
			number: 3,
			local_date: '2026-10-12',
			composed_at: '2026-10-12T10:00:00Z',
			status: 'ready',
			item_count: 0,
			cut_window_count: 0,
			cut_seen_count: 0,
			cut_count: 0
		};
		res.end(
			JSON.stringify({ edition, previous: null, next: null, recent: [edition], has_more: false })
		);
		return;
	}
	if (url.pathname === `/v1/editions/${EDITION_ID}/replay`) {
		const level = url.searchParams.get('level');
		res.end(JSON.stringify(receipt(level === 'recipe' ? 'recipe' : 'render')));
		return;
	}
	res.statusCode = 404;
	res.end(JSON.stringify({ code: 'not_found' }));
});

let app: ChildProcess;

function replayRequests(level?: string): string[] {
	return requests.filter(
		(url) =>
			url.startsWith(`/v1/editions/${EDITION_ID}/replay`) &&
			(level ? url.includes(`level=${level}`) : true)
	);
}

test.beforeAll(async () => {
	await new Promise<void>((resolve) => api.listen(0, '127.0.0.1', resolve));
	app = spawn(process.execPath, ['build/index.js'], {
		env: {
			...process.env,
			PORT: '4194',
			HOST: '127.0.0.1',
			ORIGIN,
			INTERNAL_API_URL: `http://127.0.0.1:${(api.address() as AddressInfo).port}`
		},
		stdio: 'ignore'
	});
	await expect
		.poll(async () => {
			try {
				return (await fetch(`${ORIGIN}/papers/${PROFILE}/editions/3/replay`, { redirect: 'manual' }))
					.status;
			} catch {
				return 0;
			}
		})
		.toBe(303);
});

test.afterAll(async () => {
	app?.kill();
	await new Promise<void>((resolve) => api.close(() => resolve()));
});

test.beforeEach(() => {
	requests.length = 0;
});

test('without JavaScript: render-only default, explicit native form, comparison and no recipe anchor', async () => {
	const browser = await chromium.launch();
	const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 1280, height: 900 } });
	await context.addCookies([{ name: 'tdt_session', value: 'replay-lab-e2e', url: ORIGIN }]);
	const page = await context.newPage();
	try {
		await page.goto(`${ORIGIN}/papers/${PROFILE}/editions/3/replay`);
		await expect(page.locator('h1')).toHaveText('Replay lab');
		await expect(page.locator('[data-replay-level="render"]')).toHaveCount(1);
		await expect(page.locator('[data-replay-level="recipe"]')).toHaveCount(0);
		await expect(page.locator('[data-replay-level="render"] [data-status-word]')).toHaveText('Stored pages verified');
		await expect(page.locator('a[href*="check=recipe"]')).toHaveCount(0);
		await expect(page.locator('form[method="get"]')).toBeVisible();
		expect(replayRequests('render')).toHaveLength(1);
		expect(replayRequests('recipe')).toHaveLength(0);

		await page.getByRole('button', { name: 'Run recomposition' }).click();
		await page.waitForURL(/check=recipe/);
		await expect(page.locator('[data-replay-level="render"]')).toHaveCount(1);
		await expect(page.locator('[data-replay-level="recipe"]')).toHaveCount(1);
		await expect(page.locator('[data-replay-level="recipe"] [data-status-word]')).toHaveText('Recomposed pages matched');
		await expect(page.locator('table[class*="compare-table"]')).toBeVisible();
		await expect(page.locator('[data-compare-check]')).toHaveCount(17);
		await expect(page.locator('[data-compare-stage]')).toHaveCount(5);
		await expect(page.locator('a[href*="check=recipe"]')).toHaveCount(0);
		expect(replayRequests('render')).toHaveLength(2);
		expect(replayRequests('recipe')).toHaveLength(1);
	} finally {
		await browser.close();
	}
});

test('hover preload never runs the recipe and the run control is keyboard focusable', async () => {
	const browser = await chromium.launch();
	const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
	await context.addCookies([{ name: 'tdt_session', value: 'replay-lab-e2e', url: ORIGIN }]);
	const page = await context.newPage();
	try {
		await page.goto(`${ORIGIN}/papers/${PROFILE}/editions/3/replay`);
		await expect(page.locator('[data-replay-level="render"]')).toHaveCount(1);
		expect(replayRequests('recipe')).toHaveLength(0);
		await page.getByRole('link', { name: /Back to edition/ }).hover();
		await page.waitForTimeout(350);
		expect(replayRequests('recipe')).toHaveLength(0);
		await expect(page.locator('a[href*="check=recipe"]')).toHaveCount(0);
		await page.locator('.back-link a').focus();
		await page.keyboard.press('Tab');
		const focused = await page.locator('.run-button').evaluate((el) => ({
			active: document.activeElement === el,
			outline: getComputedStyle(el).outlineStyle
		}));
		expect(focused.active).toBe(true);
		expect(focused.outline).not.toBe('none');
	} finally {
		await browser.close();
	}
});

test('night and day text contrast meets WCAG AA across every visible lab selector', async () => {
	const browser = await chromium.launch();
	try {
		for (const theme of ['day', 'night'] as const) {
			const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
			await context.addCookies([{ name: 'tdt_session', value: 'replay-lab-e2e', url: ORIGIN }]);
			const page = await context.newPage();
			await page.route('**/api/appearance/prefs', (route) =>
				route.fulfill({
					json: {
						user_id: PROFILE,
						write_token: 'appearance-token',
						saved: true,
						preferences: { time_preference: theme }
					}
				})
			);
			try {
				await page.goto(`${ORIGIN}/papers/${PROFILE}/editions/3/replay?check=recipe`);
				await expect(page.locator('h1')).toHaveText('Replay lab');
				await page.waitForFunction((expected) => document.body.dataset.time === expected, theme);
				const rows = await labContrastRows(page);
				expect(rows.length, `${theme} visible selectors`).toBeGreaterThanOrEqual(26);
				for (const row of rows) {
					expect(
						row.ratio,
						`${theme} ${row.selector}: ${row.ratio}:1 (${row.color} on ${row.background}) "${row.text}"`
					).toBeGreaterThanOrEqual(row.threshold);
				}
			} finally {
				await context.close();
			}
		}
	} finally {
		await browser.close();
	}
});

test('phone stacks the comparison, reduced motion is still, and print hides the run control but keeps facts', async () => {
	const browser = await chromium.launch();
	const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 375, height: 800 } });
	await context.addCookies([{ name: 'tdt_session', value: 'replay-lab-e2e', url: ORIGIN }]);
	const page = await context.newPage();
	try {
		await page.goto(`${ORIGIN}/papers/${PROFILE}/editions/3/replay?check=recipe`);
		const cards = page.locator('.replay-card');
		await expect(cards).toHaveCount(2);
		const first = await cards.nth(0).boundingBox();
		const second = await cards.nth(1).boundingBox();
		expect(first && second && second.y).toBeGreaterThanOrEqual((first?.y ?? 0) + (first?.height ?? 0) - 1);
		const motion = await page.locator('.replay-card').first().evaluate((el) => {
			const style = getComputedStyle(el);
			return { animation: style.animationName, transition: style.transitionDuration };
		});
		expect(motion.animation).toBe('none');
		expect(motion.transition).toBe('0s');
		await page.emulateMedia({ media: 'print' });
		await expect(page.locator('.run-form')).toBeHidden();
		await expect(page.locator('.back-link')).toBeHidden();
		await expect(page.locator('.replay-card').first()).toBeVisible();
		await expect(page.locator('[data-replay-level="render"] [data-status-word]')).toHaveText('Stored pages verified');
		await expect(page.locator('.receipt-details').first()).toBeHidden();
	} finally {
		await browser.close();
	}
});
