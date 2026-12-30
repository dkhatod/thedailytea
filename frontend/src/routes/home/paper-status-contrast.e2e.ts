import { expect, test, type BrowserContext, type Page } from '@playwright/test';
import { skipEntrance } from './homepage-support';

type Viewport = { width: number; height: number };
type Theme = 'day' | 'night';
type Scenario = 'running_late' | 'press_stopped' | 'edition_failed' | 'unavailable';

interface ContrastRow {
	selector: string;
	text: string;
	color: string;
	background: string;
	ratio: number;
	threshold: number;
	focused: boolean;
	focusVisible: boolean;
	outlineStyle: string;
	outlineWidth: number;
	outlineRatio: number;
	rect: { left: number; right: number; top: number; bottom: number; width: number; height: number };
}

interface StatusProbe {
	rows: ContrastRow[];
	rect: { left: number; right: number; width: number; height: number } | null;
	scrollWidth: number;
	viewportWidth: number;
}

const VIEWPORTS: Viewport[] = [
	{ width: 1440, height: 1000 },
	{ width: 390, height: 844 }
];
const SCENARIOS: Scenario[] = ['running_late', 'press_stopped', 'edition_failed', 'unavailable'];
const THEMES: Theme[] = ['day', 'night'];

async function asScenario(context: BrowserContext, scenario: Scenario) {
	await context.addCookies([
		{ name: 'tdt_session', value: `status-${scenario}`, url: 'http://localhost:4173' }
	]);
}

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

async function probeStatus(page: Page): Promise<StatusProbe> {
	return page.evaluate(() => {
		const parseColor = (value: string): [number, number, number, number] | null => {
			const match = /^rgba?\(([^)]+)\)$/.exec(value.trim());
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
		const composite = (
			top: [number, number, number, number],
			bottom: [number, number, number, number]
		): [number, number, number, number] => {
			const alpha = top[3];
			return [
				top[0] * alpha + bottom[0] * (1 - alpha),
				top[1] * alpha + bottom[1] * (1 - alpha),
				top[2] * alpha + bottom[2] * (1 - alpha),
				1
			];
		};
		const effectiveBackground = (element: Element): [number, number, number, number] => {
			const layers: [number, number, number, number][] = [];
			for (let node: Element | null = element; node; node = node.parentElement) {
				const color = parseColor(getComputedStyle(node).backgroundColor);
				if (color && color[3] > 0) layers.push(color);
			}
			let result: [number, number, number, number] = [255, 255, 255, 1];
			for (let index = layers.length - 1; index >= 0; index--) result = composite(layers[index], result);
			return result;
		};
		const section = document.querySelector('[data-testid="paper-status"]');
		if (!section) {
			return {
				rows: [],
				rect: null,
				scrollWidth: document.documentElement.scrollWidth,
				viewportWidth: window.innerWidth
			};
		}
		const rows = [];
		for (const element of section.querySelectorAll('h2, p, a')) {
			const style = getComputedStyle(element);
			const rect = element.getBoundingClientRect();
			if (
				style.display === 'none' ||
				style.visibility === 'hidden' ||
				parseFloat(style.opacity) === 0 ||
				rect.width === 0 ||
				rect.height === 0
			) {
				continue;
			}
			const foreground = parseColor(style.color);
			const background = effectiveBackground(element);
			const outline = parseColor(style.outlineColor);
			const outlineWidth = parseFloat(style.outlineWidth) || 0;
			if (!foreground) continue;
			const fontSize = parseFloat(style.fontSize);
			const fontWeight = parseInt(style.fontWeight, 10) || 400;
			const large = fontSize >= 24 || (fontSize >= 18.66 && fontWeight >= 700);
			rows.push({
				selector: element.tagName.toLowerCase(),
				text: (element.textContent ?? '').trim().slice(0, 80),
				color: style.color,
				background: `rgb(${Math.round(background[0])}, ${Math.round(background[1])}, ${Math.round(background[2])})`,
				ratio: Number(contrast([foreground[0], foreground[1], foreground[2], 1], background).toFixed(2)),
				threshold: large ? 3 : 4.5,
				focused: element === document.activeElement,
				focusVisible: element.matches(':focus-visible'),
				outlineStyle: style.outlineStyle,
				outlineWidth,
				outlineRatio:
					outline && outlineWidth > 0
						? Number(contrast([outline[0], outline[1], outline[2], 1], background).toFixed(2))
						: 0,
				rect: {
					left: rect.left,
					right: rect.right,
					top: rect.top,
					bottom: rect.bottom,
					width: rect.width,
					height: rect.height
				}
			});
		}
		const bounds = section.getBoundingClientRect();
		return {
			rows,
			rect: { left: bounds.left, right: bounds.right, width: bounds.width, height: bounds.height },
			scrollWidth: document.documentElement.scrollWidth,
			viewportWidth: window.innerWidth
		};
	});
}

function readableFailures(label: string, probe: StatusProbe): string[] {
	const failures: string[] = [];
	if (!probe.rect) failures.push(`${label}: status banner missing`);
	if (probe.rows.length === 0) failures.push(`${label}: no visible status text`);
	for (const row of probe.rows) {
		if (row.ratio < row.threshold) {
			failures.push(
				`${label}: ${row.selector} contrast ${row.ratio}:1 < ${row.threshold}:1 (${row.color} on ${row.background}) "${row.text}"`
			);
		}
		if (row.rect.left < -0.5 || row.rect.right > probe.viewportWidth + 0.5) {
			failures.push(
				`${label}: ${row.selector} outside viewport (${row.rect.left.toFixed(1)}..${row.rect.right.toFixed(1)} of ${probe.viewportWidth})`
			);
		}
	}
	if (probe.rect && (probe.rect.left < -0.5 || probe.rect.right > probe.viewportWidth + 0.5)) {
		failures.push(
			`${label}: banner outside viewport (${probe.rect.left.toFixed(1)}..${probe.rect.right.toFixed(1)} of ${probe.viewportWidth})`
		);
	}
	return failures;
}

for (const theme of THEMES) {
	test(`home status banner stays readable in ${theme} across states and viewports`, async ({ context, page }) => {
		await setAppearance(page, theme);
		await page.setViewportSize(VIEWPORTS[0]);
		const failures: string[] = [];
		for (const scenario of SCENARIOS) {
			await asScenario(context, scenario);
			await page.goto('/home');
			await expect(page.locator('body')).toHaveAttribute('data-time', theme);
			await skipEntrance(page);
			const status = page.getByTestId('paper-status');
			await expect(status).toBeVisible();
			const expectedTags = (scenario === 'edition_failed' ? ['h2', 'p', 'a'] : ['h2', 'p']).sort();
			for (const viewport of VIEWPORTS) {
				await page.setViewportSize(viewport);
				await expect(status).toBeVisible();
				const probe = await probeStatus(page);
				expect(
					probe.rows.map((row) => row.selector).sort(),
					`${theme} ${scenario} ${viewport.width} status parts`
				).toEqual(expectedTags);
				failures.push(...readableFailures(`${theme} ${scenario} ${viewport.width}x${viewport.height}`, probe));
			}
		}
		expect(failures, failures.join('\n')).toEqual([]);
	});
}

for (const theme of THEMES) {
	test(`status action keeps contrast through hover, focus, reduced motion and print in ${theme}`, async ({
		context,
		page
	}) => {
		await setAppearance(page, theme);
		await page.setViewportSize(VIEWPORTS[0]);
		await asScenario(context, 'edition_failed');
		await page.goto('/home');
		await expect(page.locator('body')).toHaveAttribute('data-time', theme);
		await skipEntrance(page);
		const status = page.getByTestId('paper-status');
		const link = status.getByRole('link', { name: /Generate my paper/ });
		await expect(link).toBeVisible();

		await link.hover();
		const hoverProbe = await probeStatus(page);
		expect(readableFailures(`${theme} hover`, hoverProbe)).toEqual([]);

		let focused = false;
		for (let index = 0; index < 40 && !focused; index++) {
			await page.keyboard.press('Tab');
			focused = await link.evaluate((element) => element === document.activeElement);
		}
		expect(focused, `${theme} status link reachable by Tab`).toBe(true);
		const focusProbe = await probeStatus(page);
		expect(readableFailures(`${theme} focus`, focusProbe)).toEqual([]);
		const focusedRow = focusProbe.rows.find((row) => row.selector === 'a');
		expect(focusedRow?.focused, `${theme} status link focused`).toBe(true);
		expect(focusedRow?.focusVisible, `${theme} status link focus-visible`).toBe(true);
		expect(focusedRow?.outlineStyle, `${theme} status focus outline style`).not.toBe('none');
		expect(focusedRow?.outlineWidth, `${theme} status focus outline width`).toBeGreaterThanOrEqual(2);
		expect(focusedRow?.outlineRatio, `${theme} status focus outline contrast`).toBeGreaterThanOrEqual(3);

		await page.emulateMedia({ reducedMotion: 'reduce' });
		expect(readableFailures(`${theme} reduced motion`, await probeStatus(page))).toEqual([]);
		await expect(status).toHaveCSS('transition-duration', '0s');
		await expect(page.locator('.cover').first()).toHaveCSS('transition-duration', '0s');

		await page.emulateMedia({ media: 'print' });
		await expect(status).toBeVisible();
		expect(readableFailures(`${theme} print`, await probeStatus(page))).toEqual([]);
	});
}

