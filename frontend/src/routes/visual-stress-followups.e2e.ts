import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { skipEntrance } from './home/homepage-support';

type Theme = 'day' | 'night';
type Viewport = { width: number; height: number };
interface TextSpec { name: string; selector: string; index?: number; pseudo?: string; minRatio?: number; backgroundSelector?: string; }
interface TextRow { name: string; text: string; color: string; background: string; ratio: number; required: number; }
interface FocusSpec { name: string; selector: string; index: number; backgroundSelector?: string; }
interface FocusRow { name: string; outline: string; width: number; style: string; offset: number; background: string; ratio: number; }

const VIEWPORTS: Viewport[] = [
	{ width: 1440, height: 1000 },
	{ width: 390, height: 844 },
	{ width: 320, height: 700 }
];

async function setAppearance(page: Page, theme: Theme) {
	await page.route('**/api/appearance/prefs', (route) =>
		route.fulfill({
			json: { user_id: 'test-user', write_token: 'appearance-test-token', saved: true, preferences: { time_preference: theme } }
		})
	);
}

async function openAs(context: BrowserContext, baseURL: string | undefined, page: Page, path: string, theme: Theme, testInfo: { testId: string; repeatEachIndex: number; retry: number }, prefix = 'vsf') {
	const session = prefix === 'status-catchup'
		? 'status-catchup'
		: prefix + '-' + theme + '-' + testInfo.testId + '-' + testInfo.repeatEachIndex + '-' + testInfo.retry;
	await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL ?? 'http://localhost:4173' }]);
	await page.goto(path);
	await expect(page.locator('body')).toHaveAttribute('data-time', theme);
}

async function measureText(page: Page, specs: TextSpec[]): Promise<{ rows: TextRow[]; failures: string[]; overflow: boolean }> {
	return page.evaluate((input) => {
		const canvas = document.createElement('canvas');
		canvas.width = 1;
		canvas.height = 1;
		const context = canvas.getContext('2d')!;
		const colorToRgba = (value: string): [number, number, number, number] => {
			context.clearRect(0, 0, 1, 1);
			context.fillStyle = '#000';
			context.fillStyle = value;
			context.fillRect(0, 0, 1, 1);
			const data = context.getImageData(0, 0, 1, 1).data;
			return [data[0], data[1], data[2], data[3] / 255];
		};
		const linear = (channel: number) => {
			const value = channel / 255;
			return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
		};
		const luminance = (rgb: [number, number, number]) => 0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2]);
		const composite = (top: [number, number, number, number], bottom: [number, number, number, number]): [number, number, number, number] => [
			top[0] * top[3] + bottom[0] * (1 - top[3]),
			top[1] * top[3] + bottom[1] * (1 - top[3]),
			top[2] * top[3] + bottom[2] * (1 - top[3]),
			1
		];
		const contrast = (foreground: [number, number, number, number], background: [number, number, number, number]) => {
			const solid = composite(foreground, background);
			const first = luminance([solid[0], solid[1], solid[2]]);
			const second = luminance([background[0], background[1], background[2]]);
			return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
		};
		const effectiveBackground = (element: Element, overrideSelector?: string): [number, number, number, number] => {
			const layers: [number, number, number, number][] = [];
			const start = overrideSelector ? document.querySelector(overrideSelector) : element;
			for (let node: Element | null = start; node; node = node.parentElement) {
				const layer = colorToRgba(getComputedStyle(node).backgroundColor);
				if (layer[3] > 0) layers.push(layer);
				if (layer[3] >= 1 && !overrideSelector) break;
			}
			let result: [number, number, number, number] = [255, 255, 255, 1];
			for (let index = layers.length - 1; index >= 0; index--) result = composite(layers[index], result);
			return result;
		};
		const rows: TextRow[] = [];
		const failures: string[] = [];
		for (const spec of input) {
			const element = document.querySelectorAll(spec.selector)[spec.index ?? 0];
			if (!element) {
				failures.push(spec.name + ': missing ' + spec.selector);
				continue;
			}
			const style = getComputedStyle(element, spec.pseudo ?? null);
			const rect = element.getBoundingClientRect();
			if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0 || rect.width === 0 || rect.height === 0) {
				failures.push(spec.name + ': not visible');
				continue;
			}
			const foreground = colorToRgba(style.color);
			const background = effectiveBackground(element, spec.backgroundSelector);
			const ratio = Number(contrast(foreground, background).toFixed(2));
			const row: TextRow = {
				name: spec.name,
				text: (element.textContent ?? '').trim().replace(/\s+/g, ' ').slice(0, 60),
				color: style.color,
				background: 'rgb(' + Math.round(background[0]) + ', ' + Math.round(background[1]) + ', ' + Math.round(background[2]) + ')',
				ratio,
				required: spec.minRatio ?? 4.5
			};
			rows.push(row);
			if (ratio < row.required) failures.push(row.name + ' ' + ratio + ':1 < ' + row.required + ':1 (' + row.color + ' on ' + row.background + ') ' + row.text);
		}
		return { rows, failures, overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 };
	}, specs);
}

async function keyboardFocus(page: Page, specs: FocusSpec[], label: string, failures: string[]): Promise<FocusRow[]> {
	const rows: FocusRow[] = [];
	const seen = new Set<string>();
	for (let step = 0; step < 100 && seen.size < specs.length; step++) {
		await page.keyboard.press('Tab');
		const result = await page.evaluate((input) => {
			const canvas = document.createElement('canvas');
			canvas.width = 1;
			canvas.height = 1;
			const context = canvas.getContext('2d')!;
			const colorToRgba = (value: string): [number, number, number, number] => {
				context.clearRect(0, 0, 1, 1);
				context.fillStyle = '#000';
				context.fillStyle = value;
				context.fillRect(0, 0, 1, 1);
				const data = context.getImageData(0, 0, 1, 1).data;
				return [data[0], data[1], data[2], data[3] / 255];
			};
			const linear = (channel: number) => {
				const value = channel / 255;
				return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
			};
			const luminance = (rgb: [number, number, number]) => 0.2126 * linear(rgb[0]) + 0.7152 * linear(rgb[1]) + 0.0722 * linear(rgb[2]);
			const composite = (top: [number, number, number, number], bottom: [number, number, number, number]): [number, number, number, number] => [
				top[0] * top[3] + bottom[0] * (1 - top[3]),
				top[1] * top[3] + bottom[1] * (1 - top[3]),
				top[2] * top[3] + bottom[2] * (1 - top[3]),
				1
			];
			const contrast = (foreground: [number, number, number, number], background: [number, number, number, number]) => {
				const solid = composite(foreground, background);
				const first = luminance([solid[0], solid[1], solid[2]]);
				const second = luminance([background[0], background[1], background[2]]);
				return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
			};
			const effectiveBackground = (start: Element, overrideSelector?: string): [number, number, number, number] => {
				const layers: [number, number, number, number][] = [];
				const origin = overrideSelector ? document.querySelector(overrideSelector) : start;
				for (let node: Element | null = origin; node; node = node.parentElement) {
					const layer = colorToRgba(getComputedStyle(node).backgroundColor);
					if (layer[3] > 0) layers.push(layer);
					if (layer[3] >= 1 && !overrideSelector) break;
				}
				let result: [number, number, number, number] = [255, 255, 255, 1];
				for (let index = layers.length - 1; index >= 0; index--) result = composite(layers[index], result);
				return result;
			};
			const active = document.activeElement;
			if (!active || active === document.body) return null;
			const spec = input.find((candidate) => document.querySelectorAll(candidate.selector)[candidate.index] === active);
			if (!spec) return null;
			const style = getComputedStyle(active);
			const background = effectiveBackground(active.parentElement ?? active, spec.backgroundSelector);
			const outline = colorToRgba(style.outlineColor);
			const row: FocusRow = {
				name: spec.name,
				outline: style.outlineColor,
				width: parseFloat(style.outlineWidth) || 0,
				style: style.outlineStyle,
				offset: parseFloat(style.outlineOffset) || 0,
				background: 'rgb(' + Math.round(background[0]) + ', ' + Math.round(background[1]) + ', ' + Math.round(background[2]) + ')',
				ratio: Number(contrast(outline, background).toFixed(2))
			};
			return { row, visible: active.matches(':focus-visible') };
		}, specs);
		if (!result || seen.has(result.row.name)) continue;
		seen.add(result.row.name);
		rows.push(result.row);
		const prefix = label + ' ' + result.row.name;
		if (!result.visible) failures.push(prefix + ': focused element is not :focus-visible');
		if (result.row.style === 'none' || result.row.width < 2) failures.push(prefix + ': outline not visible (' + result.row.style + ' ' + result.row.width + 'px)');
		if (result.row.offset < 2) failures.push(prefix + ': outline-offset ' + result.row.offset + 'px < 2px');
		if (result.row.ratio < 3) failures.push(prefix + ': focus ring ' + result.row.ratio + ':1 < 3:1 (' + result.row.outline + ' on ' + result.row.background + ')');
	}
	for (const spec of specs) if (!seen.has(spec.name)) failures.push(label + ' ' + spec.name + ': keyboard focus never reached');
	return rows;
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('profile masthead focus rings stay readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await openAs(context, baseURL, page, '/profile', theme, testInfo, 'profile');
			const size = theme + ' ' + viewport.width + 'x' + viewport.height;
			await keyboardFocus(page, [
				{ name: 'profile-brand', selector: '.mastbar .brand', index: 0, backgroundSelector: '.weather-ground' },
				...[0, 1, 2, 3, 4].map((index) => ({ name: 'profile-nav-' + index, selector: '.mastbar nav a', index, backgroundSelector: '.weather-ground' }))
			], size + ' profile', failures);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('home controls and catchup text stay readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			const size = theme + ' ' + viewport.width + 'x' + viewport.height;
			await openAs(context, baseURL, page, '/home', theme, testInfo, 'status-catchup');
			await expect(page.locator('.hero-side .reading-status')).toHaveText('New today');
			await expect(page.locator('.hero-side .late-note')).toBeVisible();
			const text = await measureText(page, [
				{ name: 'home-reading-status', selector: '.hero-side .reading-status', minRatio: 4.5 },
				{ name: 'home-catchup-note', selector: '.hero-side .late-note', minRatio: 4.5 }
			]);
			if (text.overflow) failures.push(size + ' home horizontal overflow');
			for (const failure of text.failures) failures.push(size + ' ' + failure);
			await keyboardFocus(page, [
				{ name: 'home-covers', selector: '.newsstand .seg button', index: 0 },
				{ name: 'home-list', selector: '.newsstand .seg button', index: 1 },
				{ name: 'home-settle', selector: '.newsstand .read-link', index: 0 },
				{ name: 'home-tend', selector: '.newsstand .colophon a', index: 0 }
			], size + ' home', failures);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('sources search text and placeholder stay readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await openAs(context, baseURL, page, '/sources', theme, testInfo, 'sources');
			const search = page.locator('.source-toolbar .search');
			await expect(search).toBeVisible();
			const size = theme + ' ' + viewport.width + 'x' + viewport.height;
			const measured = await measureText(page, [
				{ name: 'sources-search-text', selector: '.source-toolbar .search', minRatio: 4.5 },
				{ name: 'sources-search-placeholder', selector: '.source-toolbar .search', pseudo: '::placeholder', minRatio: 4.5 }
			]);
			if (measured.overflow) failures.push(size + ' sources horizontal overflow');
			for (const failure of measured.failures) failures.push(size + ' ' + failure);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('home decorative motion stops under reduced motion in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await context.addCookies([
				{ name: 'tdt_session', value: 'rm-' + theme + '-' + testInfo.testId + '-' + viewport.width, url: baseURL ?? 'http://localhost:4173' },
				{ name: 'tdt_pending_delivery', value: '1', url: (baseURL ?? 'http://localhost:4173') + '/home' }
			]);
			await page.emulateMedia({ reducedMotion: 'reduce' });
			await page.goto('/home');
			await expect(page.locator('body')).toHaveAttribute('data-time', theme);
			const info = await page.evaluate(() => {
				const running: string[] = [];
				for (const element of document.querySelectorAll('*')) {
					const style = getComputedStyle(element);
					if (style.animationName !== 'none' && style.animationPlayState === 'running') running.push(style.animationName);
				}
				const newsstand = document.querySelector('.newsstand') as HTMLElement | null;
				const greeting = document.querySelector('.greeting') as HTMLElement | null;
				const cover = document.querySelector('.cover') as HTMLElement | null;
				const coverStyle = cover ? getComputedStyle(cover) : null;
				return {
					matches: window.matchMedia('(prefers-reduced-motion: reduce)').matches,
					runningCount: running.length,
					sample: running.slice(0, 8),
					newsstandVisible: !!newsstand && newsstand.getBoundingClientRect().width > 0 && getComputedStyle(newsstand).visibility !== 'hidden',
					textLength: (newsstand?.innerText ?? '').trim().length,
					greetingVisible: !!greeting && greeting.getBoundingClientRect().width > 0,
					coverVisible: !!cover && cover.getBoundingClientRect().width > 0,
					coverTransition: coverStyle?.transitionDuration ?? ''
				};
			});
			const size = theme + ' ' + viewport.width + 'x' + viewport.height;
			if (!info.matches) failures.push(size + ': reduced motion media query did not match');
			if (info.runningCount !== 0) failures.push(size + ': ' + info.runningCount + ' animations still run under reduce (' + info.sample.join(', ') + ')');
			if (!info.newsstandVisible || info.textLength < 50 || !info.greetingVisible || !info.coverVisible) failures.push(size + ': content hidden under reduce ' + JSON.stringify(info));
			if (info.coverTransition !== '0s') failures.push(size + ': cover transition still ' + info.coverTransition);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('touched pages keep content visible in print in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		await page.setViewportSize(VIEWPORTS[0]);
		await page.emulateMedia({ media: 'print' });
		for (const [label, path, selector] of [
			['profile', '/profile', '.profile-desk main h1'],
			['home', '/home', '.newsstand .greeting'],
			['sources', '/sources', '.sources-desk h1']
		] as const) {
			await openAs(context, baseURL, page, path, theme, testInfo, 'print-' + label);
			if (label === 'home') await skipEntrance(page);
			const target = page.locator(selector);
			await expect(target).toBeVisible();
			const box = await target.boundingBox();
			if (!box || box.width < 10 || box.height < 10) failures.push(theme + ' ' + label + ': print content too small ' + JSON.stringify(box));
			const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 1);
			if (overflow) failures.push(theme + ' ' + label + ': print horizontal overflow');
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}
