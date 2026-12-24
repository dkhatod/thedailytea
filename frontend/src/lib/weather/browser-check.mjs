// Standalone, mocked browser checks: node src/lib/weather/browser-check.mjs
// Builds in memory. No server, real location, or external provider requests.
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';
import { compile } from 'svelte/compiler';
import { chromium, webkit } from '@playwright/test';

const directory = fileURLToPath(new URL('.', import.meta.url));
const bundle = await build({
	configFile: false,
	logLevel: 'error',
	resolve: { conditions: ['browser'] },
	plugins: [{
		name: 'weather-check',
		resolveId(id) { if (id === directory + 'weather-check') return '\0weather-check'; },
		load(id) {
			if (id !== '\0weather-check') return;
			return `import { mount, unmount } from 'svelte';
import Panel from ${JSON.stringify(directory + 'WeatherPanel.svelte')};
import Backdrop from ${JSON.stringify(directory + 'WeatherBackdrop.svelte')};
window.themes = [];
window.panel = mount(Panel, {target: document.getElementById('panel'), props: { onweather: theme => window.themes.push(theme) }});
mount(Backdrop, {target: document.getElementById('backdrop'), props: {theme: 'rain'}});
window.removePanel = () => unmount(window.panel);`;
		},
		transform(source, id) {
			if (id.endsWith('.svelte')) return compile(source, { filename: id, generate: 'client', css: 'injected' }).js;
		}
	}],
	build: { write: false, minify: false, lib: { entry: directory + 'weather-check', formats: ['iife'], name: 'WeatherCheck' } }
});
const output = Array.isArray(bundle) ? bundle[0] : bundle;
assert.ok('output' in output);
const chunk = output.output.find(file => file.type === 'chunk');
assert.ok(chunk && chunk.type === 'chunk');
const script = chunk.code;
for (const { name, engine } of [{ name: 'Chromium', engine: chromium }, { name: 'WebKit', engine: webkit }]) {
	const browser = await engine.launch();
	try {
		const page = await browser.newPage({ reducedMotion: 'reduce' });
		/** @type {string[]} */
				const errors = [];
		page.on('pageerror', error => errors.push(error.message));
		let forecasts = 0;
		let searches = 0;
		let delayForecast = false;
		let failForecast = false;
		/** @type {{ release?: () => void }} */
				const pending = {};
		let preferences = { location: null, unit: 'F', mode: 'manual' };
		await page.route('https://dailytea.test/**', route => route.fulfill({ contentType: 'text/html', body: '<button id="outside">Outside weather</button><div id="panel"></div><div id="backdrop"></div>' }));
		await page.route('https://dailytea.test/api/weather/prefs', route => {
			if (route.request().method() === 'PUT') preferences = route.request().postDataJSON();
			return route.fulfill({ json: { user_id: 'test-user', write_token: 'weather-test-token', saved: true, preferences } });
		});
		await page.route('https://geocoding-api.open-meteo.com/**', route => {
			searches++;
			return route.fulfill({ json: { results: [{ id: 1, name: 'Paris', admin1: 'Île-de-France', country: 'France', latitude: 48.8566, longitude: 2.3522 }] } });
		});
		await page.route('https://api.open-meteo.com/**', async route => {
			forecasts++;
			if (failForecast) return route.fulfill({ status: 503, body: 'Unavailable' });
			if (delayForecast) await new Promise(resolve => { pending.release = () => resolve(undefined); });
			await route.fulfill({ json: { current: { temperature_2m: 21, weather_code: 0, wind_speed_10m: 5, time: Math.floor(Date.now() / 1000) } } }).catch(() => {});
		});
		await page.goto('https://dailytea.test/');
		await page.evaluate(() => {
					/** @type {Geolocation['getCurrentPosition']} */
					const deny = (_success, fail) => fail?.({ code: 1, message: 'Denied', PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 });
					Object.defineProperty(navigator, 'geolocation', { configurable: true, value: { getCurrentPosition: deny } });
				});
		await page.addScriptTag({ content: script });
		await page.getByText('A little weather with your paper?').waitFor();
		assert.equal(forecasts + searches, 0, 'No provider requests before opt-in');
		assert.deepEqual(await page.evaluate(() => window.themes), ['neutral']);
		await page.getByRole('button', { name: 'Use my location', exact: true }).click();
		await page.getByText(/permission was denied/).waitFor();
		assert.equal(forecasts + searches, 0, 'Denied geolocation does not contact provider');
		await page.getByLabel('City name').fill('Paris');
		await page.getByRole('button', { name: 'Search', exact: true }).click();
		await page.getByRole('button', { name: 'Paris, Île-de-France, France', exact: true }).waitFor();
		assert.equal(forecasts, 0, 'Search requires explicit selection');
		await page.getByRole('button', { name: 'Paris, Île-de-France, France', exact: true }).focus();
		const saved = page.waitForResponse(response => response.url().endsWith('/api/weather/prefs') && response.request().method() === 'PUT');
		await page.keyboard.press('Enter');
		await page.getByText('70°F').waitFor();
		await saved;
		assert.equal(await page.getByRole('button', { name: 'Change location', exact: true }).evaluate(element => element === document.activeElement), true, 'City selection transfers removed result focus to Change location');
		assert.equal(await page.evaluate(() => window.themes.at(-1)), 'clear');

		assert.deepEqual(preferences.location, { version: 1, label: 'Paris, Île-de-France, France', latitude: 48.86, longitude: 2.35 });
		assert.equal(await page.locator('.particle').first().evaluate(element => getComputedStyle(element).display), 'none');
		assert.equal(await page.getByRole('button', { name: 'Pause weather animation', exact: true }).count(), 0, 'Motion control hidden under reduced motion');
		await page.emulateMedia({ reducedMotion: 'no-preference' });
		const pause = page.getByRole('button', { name: 'Pause weather animation', exact: true });
		await pause.focus();
		await page.keyboard.press('Enter');
		assert.equal(await page.locator('.cloud').first().evaluate(element => getComputedStyle(element).animationPlayState), 'paused');
		assert.equal(await page.locator('.particle').first().evaluate(element => getComputedStyle(element).animationPlayState), 'paused');
		assert.equal(await page.getByText('70°F').count(), 1, 'Pause preserves the observation');
		assert.equal(await page.evaluate(() => window.themes.at(-1)), 'clear');
		await page.keyboard.press('Enter');
		assert.equal(await page.locator('.cloud').first().evaluate(element => getComputedStyle(element).animationPlayState), 'running');
		await page.emulateMedia({ reducedMotion: 'reduce' });
		assert.equal(await page.locator('.cloud').first().evaluate(element => getComputedStyle(element).animationName), 'none');
		await page.evaluate(() => window.removePanel());
		await page.reload();
		await page.getByRole('button', { name: 'Outside weather', exact: true }).focus();
		await page.addScriptTag({ content: script });
		await page.getByText('70°F').waitFor();
		assert.equal(forecasts, 2, 'Remembered place fetched once on mount');
		assert.equal(await page.locator('#outside').evaluate(element => element === document.activeElement), true, 'Restore and forecast completion do not steal outside focus');
		await page.getByRole('button', { name: 'Change location', exact: true }).focus();
		await page.keyboard.press('Enter');
		assert.equal(await page.getByLabel('City name').evaluate(element => element === document.activeElement), true, 'Change transfers removed button focus to city input');
		failForecast = true;
		await page.getByRole('button', { name: 'Use saved place', exact: true }).click();
		await page.getByText(/Current weather is unavailable/).waitFor();
		assert.equal(await page.evaluate(() => window.themes.at(-1)), 'neutral');
		failForecast = false;
		await page.getByRole('button', { name: 'Change location', exact: true }).click();
		delayForecast = true;
		const pendingRequest = page.waitForRequest('https://api.open-meteo.com/**');
		await page.getByRole('button', { name: 'Use saved place', exact: true }).click();
		await pendingRequest;
				await page.waitForFunction(() => document.body.textContent?.includes('Looking up weather'));
		await page.getByRole('button', { name: 'Clear location', exact: true }).focus();
				await page.keyboard.press('Enter');
				assert.equal(await page.getByLabel('City name').evaluate(element => element === document.activeElement), true, 'Clear transfers removed button focus to city input');
		assert.ok(pending.release, 'Obsolete forecast is in flight');
		pending.release();
		await page.waitForTimeout(100);
		assert.equal(await page.evaluate(() => window.themes.at(-1)), 'neutral');
		assert.equal(preferences.location, null);
		assert.equal(await page.getByText('70°F').count(), 0, 'Cleared request cannot restore weather');
		assert.deepEqual(errors, []);
		console.log(`${name}: opt-in, denied geolocation, explicit city selection, persistence, restore, provider failure, clear/cancellation, callback, keyboard focus, pause/resume, reduced motion passed`);
	} finally { await browser.close(); }
}
