import { expect, test } from '@playwright/test';
import { createServer, type Server } from 'node:http';
import { spawn, type ChildProcess } from 'node:child_process';
import type { AddressInfo } from 'node:net';
import { once } from 'node:events';

const paper = '00000000-0000-4000-8000-000000000001';
const day = (offset: number) => new Date(Date.now() + offset * 86400000).toISOString().slice(0, 10);
const editions = [
	{ id: 'edition-2', paper_id: paper, number: 2, archive_date: day(0), composed_at: `${day(0)}T12:00:00Z`, item_count: 1, headline: 'A newer headline', source: 'River Dispatch', reading_minutes: 3 },
	{ id: 'edition-1', paper_id: paper, number: 1, archive_date: day(-2), composed_at: `${day(-2)}T12:00:00Z`, item_count: 1, headline: 'The oldest headline', source: 'Town Gazette', reading_minutes: 4 }
];
const summary = (edition: typeof editions[number]) => ({ id: edition.id, number: edition.number, composed_at: edition.composed_at, status: 'ready', item_count: edition.item_count, cut_window_count: 0, cut_seen_count: 0, cut_count: 0 });

let api: Server;
let app: ChildProcess;
let origin: string;
let empty = false;
let initialError = false;

test.describe.configure({ mode: 'serial' });

test.beforeAll(async () => {
	api = createServer((req, res) => {
		const url = new URL(req.url ?? '/', 'http://localhost');
		const send = (status: number, body: unknown) => {
			res.writeHead(status, { 'content-type': 'application/json' });
			res.end(JSON.stringify(body));
		};
		if (url.pathname === '/v1/archive/papers') return send(200, { items: [{ id: paper, name: 'Archive fixture paper', accent: '#785c44', style: 'classic' }] });
		if (url.pathname === '/v1/archive/months') {
			if (initialError) return send(503, { code: 'unavailable' });
			const counts = new Map<string, number>();
			for (const edition of empty ? [] : editions) counts.set(edition.archive_date.slice(0, 7), (counts.get(edition.archive_date.slice(0, 7)) ?? 0) + 1);
			return send(200, { total: empty ? 0 : editions.length, months: [...counts].map(([month, count]) => ({ month, count })) });
		}
		if (url.pathname === '/v1/archive/editions') {
			const start = url.searchParams.get('start');
			const end = url.searchParams.get('end');
			const q = url.searchParams.get('q')?.toLowerCase();
			const paperId = url.searchParams.get('paper_id');
			const items = (empty ? [] : editions).filter((edition) => (!start || edition.archive_date >= start) && (!end || edition.archive_date < end) && (!paperId || edition.paper_id === paperId) && (!q || `${edition.headline} ${edition.source}`.toLowerCase().includes(q)));
			return send(200, { items, next_cursor: null, total: items.length });
		}
		if (url.pathname === '/v1/me/weather') return send(200, { user_id: 'a', write_token: 'weather-archive', saved: false, preferences: { location: null, unit: 'F' } });
		if (url.pathname === '/v1/me/appearance') return send(200, { user_id: 'a', write_token: 'appearance-archive', saved: false, preferences: { time_preference: 'auto' } });
		if (url.pathname === '/v1/me') return send(200, { id: 'user-a', username: 'reader', timezone: 'UTC', role: 'user', onboarded: true, avatar_url: null });
		if (url.pathname === `/v1/profiles/${paper}/editions`) return send(200, { items: editions.map(summary), next_cursor: null });
		const match = url.pathname.match(new RegExp(`^/v1/profiles/${paper}/editions/by-number/(\\d+)$`));
		if (match) {
			const number = Number(match[1]);
			const direction = url.searchParams.get('neighbour');
			const found = editions.find((edition) => edition.number === number + (direction === 'older' ? -1 : direction === 'newer' ? 1 : 0));
			return found ? send(200, summary(found)) : send(404, { code: 'not_found' });
		}
		const detail = editions.find((edition) => url.pathname === `/v1/editions/${edition.id}`);
		if (detail) return send(200, {
			id: detail.id, profile_id: paper, number: detail.number, composed_at: detail.composed_at, status: 'ready',
			frozen_layout: { schema: 1, name: 'Front page', sections: [{ key: 'front', title: 'Front Page', span: 12, style: 'lead' }] },
			frozen_sources: {}, cut_window_count: 0, cut_seen_count: 0,
			items: [{ section_key: 'front', position: 0, title: detail.headline, url: 'https://example.com/story', reasons: [] }]
		});
		return send(404, { code: 'not_found' });
	});
	await new Promise<void>((resolve) => api.listen(0, '127.0.0.1', resolve));
	app = spawn(process.execPath, ['build/index.js'], {
		env: { ...process.env, PORT: '0', HOST: '127.0.0.1', INTERNAL_API_URL: `http://127.0.0.1:${(api.address() as AddressInfo).port}`, SAMPLE_EDITIONS: '0' },
		stdio: ['ignore', 'pipe', 'pipe']
	});
	origin = await new Promise<string>((resolve, reject) => {
		let output = '';
		const timer = setTimeout(() => reject(new Error(`Archive app did not start: ${output}`)), 15000);
		app.stdout!.on('data', (chunk: Buffer) => {
			output += chunk.toString();
			const match = output.match(/Listening on (http:\/\/127\.0\.0\.1:\d+)/);
			if (match) { clearTimeout(timer); resolve(match[1]); }
		});
		app.stderr!.on('data', (chunk: Buffer) => { output += chunk.toString(); });
		app.once('error', (error) => { clearTimeout(timer); reject(error); });
		app.once('exit', (code) => { clearTimeout(timer); reject(new Error(`Archive app exited ${code}: ${output}`)); });
	});
});

test.afterAll(async () => {
	if (app && app.exitCode === null) { app.kill(); await once(app, 'exit'); }
	if (api) await new Promise<void>((resolve, reject) => api.close((error) => error ? reject(error) : resolve()));
});

test.beforeEach(async ({ context }) => {
	empty = false;
	initialError = false;
	await context.addCookies([{ name: 'tdt_session', value: 'archive-e2e', url: origin }]);
});

test('calendar opens the day drawer and its edition reader @smoke', async ({ page }) => {
	const response = await page.goto(`${origin}/archive`);
	expect(response?.headers()['cache-control']).toContain('no-store');
	const calendar = page.getByRole('region', { name: 'Archive calendar' });
	const date = new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${editions[0].archive_date}T00:00:00Z`));
	await calendar.getByRole('button', { name: `${date}, 1 edition` }).click();
	const drawer = page.getByRole('dialog');
	await expect(drawer.getByText('A newer headline')).toBeVisible();
	const link = drawer.getByRole('link', { name: /Archive fixture paper/ });
	await expect(link).toHaveAttribute('href', `/papers/${paper}/editions/2`);
	await link.click();
	await expect(page).toHaveURL(`${origin}/papers/${paper}/editions/2`);
	await expect(page.getByText('A newer headline').first()).toBeVisible();
});

test('Escape closes the drawer and returns focus to its calendar day', async ({ page }) => {
	await page.goto(`${origin}/archive`);
	const calendar = page.getByRole('region', { name: 'Archive calendar' });
	const date = new Intl.DateTimeFormat('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' }).format(new Date(`${editions[0].archive_date}T00:00:00Z`));
	const trigger = calendar.getByRole('button', { name: `${date}, 1 edition` });
	await trigger.focus();
	await page.keyboard.press('Enter');
	await expect(page.getByRole('dialog')).toBeVisible();
	await page.keyboard.press('Escape');
	await expect(page.getByRole('dialog')).toHaveCount(0);
	await expect(trigger).toBeFocused();
});

test('search switches to List and returns matching headlines and sources', async ({ page }) => {
	await page.goto(`${origin}/archive`);
	await page.getByLabel('Search headlines and sources').fill('Town Gazette');
	await expect(page.getByRole('button', { name: 'List', exact: true })).toHaveAttribute('aria-pressed', 'true');
	const list = page.getByRole('region', { name: 'Archived editions' });
	await expect(list.getByText('The oldest headline')).toBeVisible();
	await expect(list.getByText('A newer headline')).toHaveCount(0);
	await expect(list.getByRole('heading', { name: 'Search results · 1 edition' })).toBeVisible();
});

test('unread filter uses local read markers and labels its loaded scope', async ({ page }) => {
	await page.addInitScript(({ paperId }) => localStorage.setItem(`tdt-edition-view-v1:${encodeURIComponent(paperId)}:2`, '1'), { paperId: paper });
	await page.goto(`${origin}/archive`);
	await expect(page.getByText('1 unread edition from the past week')).toBeVisible();
	await expect(page.getByRole('button', { name: 'Unread · 1 loaded' })).toBeVisible();
	await page.getByRole('button', { name: 'List', exact: true }).click();
	await page.getByRole('button', { name: 'Unread · 1 loaded' }).click();
	const list = page.getByRole('region', { name: 'Archived editions' });
	await expect(list.getByText('The oldest headline')).toBeVisible();
	await expect(list.getByText('A newer headline')).toHaveCount(0);
});

test('unread list includes a recent edition loaded outside its first list page', async ({ page }) => {
	await page.addInitScript(({ paperId }) => localStorage.setItem(`tdt-edition-view-v1:${encodeURIComponent(paperId)}:2`, '1'), { paperId: paper });
	await page.goto(`${origin}/archive`);
	await expect(page.getByText('1 unread edition from the past week')).toBeVisible();
	await page.route('**/archive/data?*', async (route) => {
		const url = new URL(route.request().url());
		if (!url.searchParams.has('start') && url.searchParams.get('resource') === 'editions') {
			await route.fulfill({ json: { items: [editions[0]], next_cursor: 'older', total: 2 } });
		} else await route.continue();
	});
	await page.getByRole('button', { name: 'List', exact: true }).click();
	await page.getByRole('button', { name: 'Unread · 1 loaded' }).click();
	await expect(page.getByRole('region', { name: 'Archived editions' }).getByText('The oldest headline')).toBeVisible();
});

test('catch-up opens the oldest unread day and marking it updates the loaded count', async ({ page }) => {
	await page.goto(`${origin}/archive`);
	await expect(page.getByText('2 unread editions from the past week')).toBeVisible();
	await page.getByRole('button', { name: 'Start with the oldest' }).click();
	const drawer = page.getByRole('dialog');
	await expect(drawer.getByText('The oldest headline')).toBeVisible();
	await drawer.getByRole('button', { name: 'Mark all as read' }).click();
	await expect(drawer.getByText('Read', { exact: true })).toBeVisible();
	await expect(page.getByRole('button', { name: 'Unread · 1 loaded' })).toBeVisible();
	await expect(page.getByText('1 unread edition from the past week')).toBeVisible();
});

test('empty archive offers a route back home', async ({ page }) => {
	empty = true;
	await page.goto(`${origin}/archive`);
	await expect(page.getByRole('heading', { name: 'Your archive starts tomorrow' })).toBeVisible();
	await expect(page.getByRole('link', { name: 'Back to today’s papers' })).toHaveAttribute('href', '/home');
	await expect(page.getByRole('group', { name: 'Archive view' })).toHaveCount(0);
});

test('month loading and error can be retried', async ({ page }) => {
	await page.goto(`${origin}/archive`);
	await expect(page.getByText('2 unread editions from the past week')).toBeVisible();
	const { promise: gate, resolve: release } = Promise.withResolvers<void>();
	let attempts = 0;
	await page.route('**/archive/data?*', async (route) => {
		const url = new URL(route.request().url());
		if (url.searchParams.get('start')?.endsWith('-01') && url.searchParams.get('limit') === '100') {
			if (++attempts === 1) { await gate; await route.fulfill({ status: 503, json: { code: 'unavailable' } }); return; }
		}
		await route.continue();
	});
	try {
		await page.getByRole('button', { name: 'Previous month' }).click();
		await expect(page.getByRole('status')).toHaveText('Opening the archive…');
		release();
		const alert = page.getByRole('alert').filter({ hasText: 'The archive could not be loaded.' });
		await expect(alert).toBeVisible();
		await alert.getByRole('button', { name: 'Try again' }).click();
		await expect(page.getByRole('region', { name: 'Archive calendar' })).toBeVisible();
		expect(attempts).toBe(2);
	} finally { release(); }
});

test('initial server error retries through a fresh archive request', async ({ page }) => {
	initialError = true;
	await page.goto(`${origin}/archive`);
	await expect(page.getByRole('heading', { name: 'The archive is unavailable.' })).toBeVisible();
	initialError = false;
	await page.getByRole('link', { name: 'Try again' }).click();
	await expect(page.getByRole('region', { name: 'Archive calendar' })).toBeVisible();
});

test('without a saved location the archive requests no weather and renders no glyphs', async ({ page }) => {
	let weatherRequests = 0;
	await page.route('**/*open-meteo.com/**', async (route) => { weatherRequests++; await route.abort(); });
	const preferences = page.waitForResponse((response) => response.url().includes('/api/weather/prefs') && response.request().method() === 'GET');
	await page.goto(`${origin}/archive`);
	expect((await preferences).status()).toBe(200);
	await expect(page.getByText('2 unread editions from the past week')).toBeVisible();
	await expect(page.locator('.calendar .weather')).toHaveCount(0);
	await page.getByRole('button', { name: 'Start with the oldest' }).click();
	await expect(page.getByRole('dialog').locator('.weather')).toHaveCount(0);
	await page.getByRole('button', { name: /Close/ }).click();
	await page.getByRole('button', { name: 'List', exact: true }).click();
	await expect(page.getByText('The oldest headline')).toBeVisible();
	await expect(page.getByRole('region', { name: 'Archived editions' }).locator('.weather')).toHaveCount(0);
	expect(weatherRequests).toBe(0);
});

test('capture archive views at requested sizes and themes', async ({ page }, testInfo) => {
	let theme: 'day' | 'night' = 'day';
	await page.route('**/api/appearance/prefs', (route) => route.fulfill({
		json: { user_id: 'a', write_token: 'appearance-archive', saved: true, preferences: { time_preference: theme } }
	}));
	for (theme of ['day', 'night'] as const) {
		await page.setViewportSize({ width: 1280, height: 900 });
		await page.goto(`${origin}/archive`);
		await expect(page.locator('body')).toHaveAttribute('data-time', theme);
		await expect(page.getByRole('region', { name: 'Archive calendar' })).toBeVisible();
		await page.screenshot({ path: testInfo.outputPath(`calendar-${theme}-1280.png`), fullPage: true });
		await page.getByRole('button', { name: 'Shelf', exact: true }).click();
		await expect(page.getByRole('region', { name: 'Monthly volumes' })).toBeVisible();
		await page.screenshot({ path: testInfo.outputPath(`shelf-${theme}-1280.png`), fullPage: true });
		await page.getByRole('button', { name: 'List', exact: true }).click();
		await expect(page.getByText('The oldest headline')).toBeVisible();
		await page.screenshot({ path: testInfo.outputPath(`list-${theme}-1280.png`), fullPage: true });
		await page.setViewportSize({ width: 768, height: 900 });
		expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
		await page.setViewportSize({ width: 375, height: 812 });
		await page.getByRole('button', { name: 'Calendar', exact: true }).click();
		await expect(page.getByRole('region', { name: 'Archive calendar' })).toBeVisible();
		await page.screenshot({ path: testInfo.outputPath(`calendar-${theme}-375.png`), fullPage: true });
	}
	theme = 'day';
	await page.setViewportSize({ width: 1280, height: 900 });
	await page.goto(`${origin}/archive`);
	await expect(page.locator('body')).toHaveAttribute('data-time', 'day');
	await expect(page.getByRole('button', { name: 'Start with the oldest' })).toBeVisible();
	await page.getByRole('button', { name: 'Start with the oldest' }).click();
	await expect(page.getByRole('dialog')).toBeVisible();
	await page.getByRole('dialog').evaluate(async (element) => { await Promise.all(element.getAnimations().map((animation) => animation.finished.catch(() => undefined))); });
	await page.screenshot({ path: testInfo.outputPath('drawer-day-1280.png'), fullPage: true });
	empty = true;
	await page.goto(`${origin}/archive`);
	await expect(page.getByRole('heading', { name: 'Your archive starts tomorrow' })).toBeVisible();
	await page.screenshot({ path: testInfo.outputPath('empty-day-1280.png'), fullPage: true });
});

test('audit archive text contrast in each view', async ({ page }) => {
	test.skip(!process.env.ARCHIVE_AXE_JS, 'Provide a local axe-core script to run contrast analysis');
	let theme: 'day' | 'night' = 'day';
	await page.route('**/api/appearance/prefs', (route) => route.fulfill({
		json: { user_id: 'a', write_token: 'appearance-archive', saved: true, preferences: { time_preference: theme } }
	}));
	for (theme of ['day', 'night'] as const) {
		for (const width of [375, 768, 1280]) {
			await page.setViewportSize({ width, height: 900 });
			await page.goto(`${origin}/archive`);
			await expect(page.locator('body')).toHaveAttribute('data-time', theme);
			await page.addScriptTag({ path: process.env.ARCHIVE_AXE_JS! });
			async function inspect(selector: string, label: string) {
				const results = await page.evaluate(async (target) => {
					// The script loaded immediately above supplies this browser-global API.
					const injected = window as unknown as { axe: { run: (context: string, options: object) => Promise<{ violations: { id: string; nodes: unknown[] }[]; incomplete: { id: string; nodes: { target: string[]; failureSummary?: string }[] }[] }> } };
					return injected.axe.run(target, { runOnly: { type: 'rule', values: ['color-contrast'] } });
				}, selector);
				console.log(`${theme} ${width} ${label}: ${JSON.stringify(results.incomplete.flatMap((item) => item.nodes.map((node) => ({ target: node.target, reason: node.failureSummary }))))}`);
				expect(results.violations).toEqual([]);
			}
			for (const view of ['Calendar', 'Shelf', 'List']) {
				await page.getByRole('button', { name: view, exact: true }).click();
				if (view === 'List') await expect(page.getByText('The oldest headline')).toBeVisible();
				await inspect('main.archive', view);
			}
			await page.getByRole('button', { name: 'Start with the oldest' }).click();
			await expect(page.getByRole('dialog')).toBeVisible();
			await inspect('dialog.drawer', 'Drawer');
			empty = true;
			await page.goto(`${origin}/archive`);
			await expect(page.getByRole('heading', { name: 'Your archive starts tomorrow' })).toBeVisible();
			await page.addScriptTag({ path: process.env.ARCHIVE_AXE_JS! });
			await inspect('main.archive', 'Empty');
			empty = false;
		}
	}
});
