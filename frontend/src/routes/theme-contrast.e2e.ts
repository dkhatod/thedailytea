import { expect, test, type BrowserContext, type Page } from '@playwright/test';

type Theme = 'day' | 'night';
type Viewport = { width: number; height: number };
interface Target { name: string; selector: string; all?: boolean; limit?: number; minRatio?: number; backgroundSelector?: string; }
interface Row { name: string; text: string; color: string; background: string; ratio: number; required: number; }
interface Measurement { rows: Row[]; failures: string[]; overflow: boolean; }

const VIEWPORTS: Viewport[] = [
	{ width: 1440, height: 1000 },
	{ width: 390, height: 844 },
	{ width: 320, height: 700 }
];

async function setAppearance(page: Page, theme: Theme) {
	await page.route('**/api/appearance/prefs', (route) =>
		route.fulfill({
			json: {
				user_id: 'test-user',
				write_token: 'appearance-test-token',
				saved: true,
				preferences: { time_preference: theme }
			}
		})
	);
}

async function openAs(context: BrowserContext, baseURL: string | undefined, page: Page, path: string, theme: Theme, testInfo: { testId: string; repeatEachIndex: number; retry: number }) {
	const session = 'theme-' + theme + '-' + testInfo.testId + '-' + testInfo.repeatEachIndex + '-' + testInfo.retry;
	await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL ?? 'http://localhost:4173' }]);
	await page.goto(path);
	await expect(page.locator('body')).toHaveAttribute('data-time', theme);
}

async function measure(page: Page, targets: Target[]): Promise<Measurement> {
	const result = await page.evaluate((specs) => {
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
		const rows = [] as Array<{ name: string; text: string; color: string; background: string; ratio: number; required: number }>;
		const failures: string[] = [];
		for (const spec of specs) {
			const elements = spec.all
				? [...document.querySelectorAll(spec.selector)].slice(0, spec.limit ?? 10)
				: [document.querySelector(spec.selector)].filter((node): node is Element => !!node);
			if (!elements.length) failures.push(spec.name + ': missing ' + spec.selector);
			elements.forEach((element, index) => {
				const style = getComputedStyle(element);
				const rect = element.getBoundingClientRect();
				if (style.display === 'none' || style.visibility === 'hidden' || parseFloat(style.opacity) === 0 || rect.width === 0 || rect.height === 0) {
					failures.push(spec.name + '#' + index + ': not visible');
					return;
				}
				const foreground = colorToRgba(style.color);
				const background = effectiveBackground(element, spec.backgroundSelector);
				const ratio = Number(contrast(foreground, background).toFixed(2));
				const fontSize = parseFloat(style.fontSize);
				const fontWeight = parseInt(style.fontWeight, 10) || 400;
				const large = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
				const required = spec.minRatio ?? (large ? 3 : 4.5);
				const row = {
					name: spec.name + '#' + index,
					text: (element.textContent ?? '').trim().replace(/\s+/g, ' ').slice(0, 60),
					color: style.color,
					background: 'rgb(' + Math.round(background[0]) + ', ' + Math.round(background[1]) + ', ' + Math.round(background[2]) + ')',
					ratio,
					required
				};
				rows.push(row);
				if (ratio < required) failures.push(row.name + ' ' + ratio + ':1 < ' + required + ':1 (' + row.color + ' on ' + row.background + ') ' + row.text);
				if (rect.left < -0.5 || rect.right > window.innerWidth + 0.5) failures.push(spec.name + '#' + index + ': outside viewport');
			});
		}
		return {
			rows,
			failures,
			overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth + 1
		};
	}, targets);
	return result;
}

interface FocusSpec { name: string; selector: string; index: number; backgroundSelector?: string; }
interface FocusRow { name: string; outline: string; width: number; style: string; offset: number; background: string; ratio: number; }

async function keyboardFocus(page: Page, specs: FocusSpec[], label: string, failures: string[]): Promise<FocusRow[]> {
	const rows: FocusRow[] = [];
	const seen = new Set<string>();
	for (let step = 0; step < 80 && seen.size < specs.length; step++) {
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
			const spec = input.specs.find((candidate) => document.querySelectorAll(candidate.selector)[candidate.index] === active);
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
		}, { specs });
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

const EXTENSIONS_TARGETS: Target[] = [
	{ name: 'brand', selector: '.mastbar .brand', minRatio: 4.5, backgroundSelector: 'main.extensions-desk' },
	{ name: 'nav', selector: '.mastbar nav a', all: true, limit: 5, minRatio: 4.5, backgroundSelector: 'main.extensions-desk' },
	{ name: 'dateline', selector: '.mastbar .dateline', minRatio: 4.5, backgroundSelector: 'main.extensions-desk' },
	{ name: 'title', selector: 'main.extensions-desk h1', minRatio: 3 },
	{ name: 'lede', selector: 'main.extensions-desk .lede', minRatio: 4.5 },
	{ name: 'jobs', selector: '.jobs a', all: true, limit: 3, minRatio: 4.5 },
	{ name: 'card-title', selector: '.card h2', minRatio: 3 },
	{ name: 'card-meta', selector: '.card .meta', minRatio: 4.5 },
	{ name: 'card-description', selector: '.card .description', minRatio: 4.5 },
	{ name: 'card-capability', selector: '.card .trust', minRatio: 4.5 }
];

const PRINT_TARGETS: Target[] = [
	{ name: 'back-link', selector: '.print-mode a', minRatio: 4.5 },
	{ name: 'caption', selector: '.print-caption', minRatio: 4.5 }
];

const ARCHIVE_TARGETS: Target[] = [
	{ name: 'heading', selector: '.archive .hello h2', minRatio: 3 },
	{ name: 'lede', selector: '.archive .hello p', minRatio: 4.5 },
	{ name: 'seg', selector: '.archive .seg a', all: true, limit: 2, minRatio: 4.5 },
	{ name: 'cover-name', selector: '.cover .c-name', minRatio: 3 },
	{ name: 'cover-dek', selector: '.cover .c-dek', minRatio: 4.5 },
	{ name: 'colophon', selector: '.colophon', minRatio: 4.5 }
];

const ARCHIVE_LIST_TARGETS: Target[] = [
	{ name: 'row-title', selector: '.row h3', minRatio: 4.5 },
	{ name: 'row-tag', selector: '.row .r-tag', minRatio: 4.5 },
	{ name: 'row-go', selector: '.row .r-go', minRatio: 4.5 },
	{ name: 'colophon', selector: '.colophon', minRatio: 4.5 }
];

async function visiblePrintCaption(page: Page): Promise<Target[]> {
	if (await page.locator('.print-caption').count()) return PRINT_TARGETS;
	return [PRINT_TARGETS[0]];
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('extensions keeps masthead, navigation and catalog readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await openAs(context, baseURL, page, '/extensions', theme, testInfo);
			const surface = await page.locator('main.extensions-desk').evaluate((element) => {
				const rect = element.getBoundingClientRect();
				return { top: rect.top, bottom: rect.bottom, height: rect.height, viewport: window.innerHeight };
			});
			if (surface.top > 0.5 || surface.bottom < surface.viewport - 0.5) failures.push(theme + ' ' + viewport.width + ': extensions surface does not paint behind the masthead ' + JSON.stringify(surface));
			const measured = await measure(page, EXTENSIONS_TARGETS);
			if (measured.overflow) failures.push(theme + ' ' + viewport.width + ': horizontal overflow');
			for (const failure of measured.failures) failures.push(theme + ' ' + viewport.width + 'x' + viewport.height + ': ' + failure);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});

	test('print navigation and chrome stay readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await openAs(context, baseURL, page, '/papers/placed/editions/45/print', theme, testInfo);
			await expect(page.locator('.print-mode a')).toHaveText('Home zine');
			const measured = await measure(page, await visiblePrintCaption(page));
			for (const failure of measured.failures) failures.push(theme + ' ' + viewport.width + 'x' + viewport.height + ' print: ' + failure);
			if (measured.overflow) failures.push(theme + ' ' + viewport.width + ': print horizontal overflow');
		}
		await page.setViewportSize(VIEWPORTS[0]);
		await openAs(context, baseURL, page, '/papers/placed/editions/45/print?home=1', theme, testInfo);
		await expect(page.locator('.print-mode a')).toHaveText('A4 pages');
		const homeMeasured = await measure(page, await visiblePrintCaption(page));
		for (const failure of homeMeasured.failures) failures.push(theme + ' home zine print: ' + failure);
		expect(failures, failures.join('\n')).toEqual([]);
	});

	test('archive chrome, cards and footer stay readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			await openAs(context, baseURL, page, '/archive', theme, testInfo);
			await page.locator('.colophon').scrollIntoViewIfNeeded();
			const dashboard = await measure(page, ARCHIVE_TARGETS);
			if (dashboard.overflow) failures.push(theme + ' ' + viewport.width + ': archive horizontal overflow');
			for (const failure of dashboard.failures) failures.push(theme + ' ' + viewport.width + 'x' + viewport.height + ' dashboard: ' + failure);
			await openAs(context, baseURL, page, '/archive?view=list', theme, testInfo);
			await page.locator('.colophon').scrollIntoViewIfNeeded();
			const list = await measure(page, ARCHIVE_LIST_TARGETS);
			if (list.overflow) failures.push(theme + ' ' + viewport.width + ': archive list horizontal overflow');
			for (const failure of list.failures) failures.push(theme + ' ' + viewport.width + 'x' + viewport.height + ' list: ' + failure);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('theme contrast holds through hover, focus, reduced motion and print in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		await page.setViewportSize(VIEWPORTS[0]);
		await openAs(context, baseURL, page, '/extensions', theme, testInfo);
		const job = page.locator('.jobs a').nth(1);
		await job.hover();
		expect((await measure(page, [{ name: 'jobs-hover', selector: '.jobs a', all: true, limit: 3, minRatio: 4.5 }])).failures).toEqual([]);
		await page.keyboard.press('Tab');
		let focused = false;
		for (let index = 0; index < 40 && !focused; index++) {
			focused = await job.evaluate((element) => element === document.activeElement);
			if (!focused) await page.keyboard.press('Tab');
		}
		expect(focused, 'extensions job link reachable by Tab').toBe(true);
		const focusStyle = await job.evaluate((element) => {
			const style = getComputedStyle(element);
			return { visible: element.matches(':focus-visible'), width: parseFloat(style.outlineWidth) || 0, style: style.outlineStyle };
		});
		expect(focusStyle.visible).toBe(true);
		expect(focusStyle.style).not.toBe('none');
		expect(focusStyle.width).toBeGreaterThanOrEqual(2);
		await page.emulateMedia({ reducedMotion: 'reduce' });
		expect((await measure(page, [{ name: 'jobs-reduced', selector: '.jobs a', all: true, limit: 3, minRatio: 4.5 }])).failures).toEqual([]);

		await page.emulateMedia({ reducedMotion: 'no-preference' });
		await openAs(context, baseURL, page, '/papers/placed/editions/45/print', theme, testInfo);
		const link = page.locator('.print-mode a');
		await link.hover();
		expect((await measure(page, [{ name: 'print-hover', selector: '.print-mode a', minRatio: 4.5 }])).failures).toEqual([]);
		await page.keyboard.press('Tab');
		await link.focus();
		const printFocus = await link.evaluate((element) => {
			const style = getComputedStyle(element);
			const rect = element.getBoundingClientRect();
			return { visible: element.matches(':focus-visible'), width: parseFloat(style.outlineWidth) || 0, style: style.outlineStyle, color: style.color, rect: [rect.left, rect.top, rect.width, rect.height] };
		});
		expect(printFocus.visible).toBe(true);
		expect(printFocus.style).not.toBe('none');
		expect(printFocus.width).toBeGreaterThanOrEqual(2);
		await page.emulateMedia({ media: 'print' });
		await expect(page.locator('.print-mode')).toHaveCSS('display', 'none');
		await expect(page.locator('.print-output')).toHaveCSS('background-color', 'rgb(255, 255, 255)');
		await expect(page.locator('.print-output')).toHaveCSS('color', 'rgb(0, 0, 0)');
		await page.emulateMedia({ media: 'screen' });

		await openAs(context, baseURL, page, '/archive', theme, testInfo);
		await page.locator('.seg a').nth(1).hover();
		expect((await measure(page, [{ name: 'seg-hover', selector: '.archive .seg a', all: true, limit: 2, minRatio: 4.5 }])).failures).toEqual([]);
		await page.locator('.cover').first().hover();
		expect((await measure(page, [{ name: 'cover-hover', selector: '.cover .c-name', minRatio: 3 }])).failures).toEqual([]);
		await page.emulateMedia({ reducedMotion: 'reduce' });
		expect((await measure(page, [{ name: 'colophon-reduced', selector: '.colophon', minRatio: 4.5 }])).failures).toEqual([]);
	});
}

for (const theme of ['day', 'night'] as Theme[]) {
	test('focus rings stay visible and readable in ' + theme, async ({ context, page, baseURL }, testInfo) => {
		await setAppearance(page, theme);
		const failures: string[] = [];
		for (const viewport of VIEWPORTS) {
			await page.setViewportSize(viewport);
			const size = theme + ' ' + viewport.width + 'x' + viewport.height;
			await openAs(context, baseURL, page, '/extensions', theme, testInfo);
			await keyboardFocus(page, [
				{ name: 'extensions-brand', selector: '.mastbar .brand', index: 0, backgroundSelector: 'main.extensions-desk' },
				...[0, 1, 2, 3, 4].map((index) => ({ name: 'extensions-nav-' + index, selector: '.mastbar nav a', index, backgroundSelector: 'main.extensions-desk' })),
				...[0, 1, 2].map((index) => ({ name: 'extensions-job-' + index, selector: '.jobs a', index }))
			], size + ' extensions', failures);
			await openAs(context, baseURL, page, '/archive', theme, testInfo);
			await keyboardFocus(page, [
				{ name: 'archive-brand', selector: '.mastbar .brand', index: 0, backgroundSelector: '.weather-ground' },
				{ name: 'archive-weather', selector: '.weather-settings .wxchip', index: 0, backgroundSelector: '.weather-ground' },
				...[0, 1, 2, 3, 4].map((index) => ({ name: 'archive-nav-' + index, selector: '.mastbar nav a', index, backgroundSelector: '.weather-ground' }))
			], size + ' archive', failures);
			await openAs(context, baseURL, page, '/papers/placed/editions/45/print', theme, testInfo);
			await keyboardFocus(page, [{ name: 'print-back-link', selector: '.print-mode a', index: 0 }], size + ' print', failures);
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}
