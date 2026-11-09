import { expect, test, type Page } from '@playwright/test';
import { CITY, LOCATION_KEY, mockWeather, openWeather, skipEntrance } from './homepage-support';

const routes = [
	{ path: '/home', label: 'Home', surface: '.newsstand' },
	{ path: '/archive', label: 'Archive', surface: '.archive' },
	{ path: '/profile', label: 'Profile', surface: '.profile-desk' },
	{ path: '/sources', label: 'My Sources', surface: '.sources-desk' }
] as const;

type WeatherRoute = (typeof routes)[number];

const ground = (page: Page) => page.locator('.app-content.weather-ground');
const backdrop = (page: Page) => page.locator('.backdrop');
const control = (page: Page) => page.locator('.mastbar details.weather-settings');
const chip = (page: Page) => control(page).locator('summary.wxchip');
const motionButton = (page: Page, paused: boolean) =>
	page.getByRole('button', {
		name: paused ? 'Resume weather animation' : 'Pause weather animation',
		exact: true
	});

async function expectRoute(page: Page, route: WeatherRoute) {
	await expect(page).toHaveURL(route.path);
	await expect(
		page.getByRole('navigation', { name: 'Primary', exact: true })
			.getByRole('link', { name: route.label, exact: true })
	).toHaveAttribute('aria-current', 'page');
	await expect(page.locator(route.surface)).toBeVisible();
	if (route.path === '/home') await skipEntrance(page);
}

async function expectRain(page: Page) {
	await expect(ground(page)).toHaveAttribute('data-weather', 'rain');
	await expect(backdrop(page)).toHaveCount(1);
	await expect(ground(page).locator('.backdrop')).toHaveCount(1);
	await expect(backdrop(page)).toHaveAttribute('data-weather', 'rain');
	await expect(page.locator('details.weather-settings')).toHaveCount(1);
	await expect(chip(page)).toBeVisible();
	await expect(chip(page)).toHaveAccessibleName(
		`Local weather: 70°F, Light rain, ${CITY}. Change location`
	);
	await expect(chip(page)).toContainText('70°F · Light rain');
	await expect(backdrop(page).locator('.cloud')).toHaveCount(5);
	await expect(backdrop(page).locator('.particle')).toHaveCount(80);
}

async function expectTransparentSurface(page: Page, route: WeatherRoute) {
	await expect(page.locator(route.surface)).toHaveCSS('background-color', 'rgba(0, 0, 0, 0)');
	await expect(page.locator(route.surface)).toHaveCSS('background-image', 'none');
}

async function backgroundStyle(page: Page) {
	return ground(page).evaluate((element) => {
		const style = getComputedStyle(element);
		return {
			color: style.backgroundColor,
			image: style.backgroundImage,
			size: style.backgroundSize,
			position: style.backgroundPosition,
			repeat: style.backgroundRepeat
		};
	});
}

async function expectEffectsPaused(page: Page, paused: boolean) {
	await expect(backdrop(page)).toHaveAttribute('data-paused', String(paused));
	await expect(motionButton(page, paused)).toBeVisible();
	const states = await backdrop(page).locator('.cloud, .particle').evaluateAll((elements) =>
		[...new Set(elements.map((element) => getComputedStyle(element).animationPlayState))]
	);
	expect(states).toEqual([paused ? 'paused' : 'running']);
}

for (const viewport of [
	{ name: 'desktop', width: 1440, height: 1000 },
	{ name: 'mobile', width: 375, height: 812 }
]) {
	test.describe(`shared weather — ${viewport.name}`, () => {
		test.use({
			viewport: { width: viewport.width, height: viewport.height },
			reducedMotion: 'no-preference'
		});

		test.beforeEach(async ({ page, context }) => {
			await context.addCookies([
				{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }
			]);
			await page.addInitScript(
				({ key, city }) => localStorage.setItem(key, JSON.stringify({
					version: 1,
					label: city,
					latitude: 48.86,
					longitude: 2.35
				})),
				{ key: LOCATION_KEY, city: CITY }
			);
		});

		for (const route of routes) {
			test(`direct entry to ${route.path} restores saved rain and the weather control`, async ({ page }) => {
				const requests = await mockWeather(page);
				await page.goto(route.path);
				await expectRoute(page, route);
				await expectRain(page);
				await expectTransparentSurface(page, route);
				await expect(control(page)).not.toHaveAttribute('open', '');
				await expectEffectsPaused(page, false);

				const bounds = await chip(page).boundingBox();
				expect(bounds).not.toBeNull();
				expect(bounds!.x).toBeGreaterThanOrEqual(0);
				expect(bounds!.x + bounds!.width).toBeLessThanOrEqual(viewport.width);
				await openWeather(page);
				await expect(page.locator('.location-meta')).toContainText(CITY);
				await expect(
					page.getByRole('region', { name: 'Local weather' }).getByText('70°F', { exact: true })
				).toBeVisible();
				const popover = await page.locator('.weather-popover').boundingBox();
				expect(popover).not.toBeNull();
				expect(popover!.x).toBeGreaterThanOrEqual(0);
				expect(popover!.x + popover!.width).toBeLessThanOrEqual(viewport.width);
				expect(requests.forecasts).toBe(1);
				expect(requests.searches).toBe(0);
			});
		}

		test('navigation preserves the exact backdrop, control, pause choice and shared ground without refetching', async ({ page }) => {
			const requests = await mockWeather(page);
			await page.goto('/home');
			await expectRoute(page, routes[0]);
			await expectRain(page);
			const originalBackdrop = await backdrop(page).evaluateHandle((element) => element);
			const originalControl = await control(page).evaluateHandle((element) => element);
			const homeBackground = await backgroundStyle(page);
			expect(homeBackground.color).not.toBe('rgba(0, 0, 0, 0)');
			const brand = page.locator('.mastbar .brand');
			const homeInk = await brand.evaluate((element) => getComputedStyle(element).color);
			await motionButton(page, false).click();
			await expectEffectsPaused(page, true);

			// Return home as well: a route-owned backdrop can otherwise pass the outward journey.
			for (const route of [...routes.slice(1), routes[0]]) {
				await page.getByRole('navigation', { name: 'Primary', exact: true })
					.getByRole('link', { name: route.label, exact: true }).click();
				await expectRoute(page, route);
				await expectRain(page);
				expect(await backdrop(page).evaluate((element, original) => element === original, originalBackdrop)).toBe(true);
				expect(await control(page).evaluate((element, original) => element === original, originalControl)).toBe(true);
				await expectEffectsPaused(page, true);
				await expectTransparentSurface(page, route);
				expect(await backgroundStyle(page)).toEqual(homeBackground);
				await expect(brand).toBeVisible();
				await expect(brand).toHaveCSS('color', homeInk);
				await openWeather(page);
				await expect(page.locator('.location-meta')).toContainText(CITY);
				await chip(page).click();
				await expect(control(page)).not.toHaveAttribute('open', '');
				expect(requests.forecasts).toBe(1);
				expect(requests.searches).toBe(0);
			}

			await motionButton(page, true).click();
			await expectEffectsPaused(page, false);
			await expectRain(page);
			expect(requests.forecasts).toBe(1);
			await originalBackdrop.dispose();
			await originalControl.dispose();
		});
	});
}
