import { expect, test } from '@playwright/test';
import { backdropCases, delivery, mockWeatherPrefs, PARIS, queueDelivery, skipButton } from './homepage-support';

// Day gradients are the pre-night-treatment values in DeliveryScene.css at the task base.
const dayBackgrounds: Record<string, string> = {
	clear: 'linear-gradient(#fbe9bd 0,#f6dca4 62%,#d9c28f 62%,#cdb482 100%)',
	cloudy: 'linear-gradient(#dcd8d0 0,#c9c4ba 62%,#b9b09d 62%,#aea48f 100%)',
	rain: 'linear-gradient(#aab4bd 0,#97a2ad 62%,#8a8f8f 62%,#7d827f 100%)',
	snow: 'linear-gradient(#e9eff5 0,#dde6ee 62%,#f4f7fa 62%,#fff 100%)',
	fog: 'linear-gradient(#d9d9d3 0,#cfcfc8 62%,#bdbbb0 62%,#b0aea2 100%)',
	wind: 'linear-gradient(#e8ecef 0,#d6e0e6 62%,#cdbf9f 62%,#bfae88 100%)',
	thunder: 'linear-gradient(#3d4553 0,#586170 62%,#3f5568 62%,#334a5c 100%)',
	blizzard: 'linear-gradient(#c3cdd7 0,#dce3ea 62%,#eef2f6 62%,#fff 100%)',
	heat: 'linear-gradient(#ffd89a 0,#f9b95f 62%,#d9a35b 62%,#c78f4a 100%)'
};

for (const weather of backdropCases) {
	for (const time of ['day', 'night'] as const) {
		test(`delivery ${weather.theme} / ${time}`, async ({ page, context, request, baseURL }, testInfo) => {
			await page.setViewportSize({ width: 1280, height: 800 });
			await page.emulateMedia({ reducedMotion: 'no-preference' });
			const session = `delivery-matrix-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
			const response = await request.put(`http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`, {
				headers: { cookie: `tdt_session=${session}`, 'x-appearance-token': `appearance-${session}` },
				data: { time_preference: time }
			});
			expect(response.ok()).toBe(true);
			await context.addCookies([{ name: 'tdt_session', value: session, url: baseURL! }]);
			await page.addInitScript(value => {
				const cached = JSON.stringify({ version: 1, value });
				localStorage.setItem('dailytea-appearance-last-v1', cached);
				localStorage.setItem('dailytea-appearance-v1:a', cached);
			}, time);
			await mockWeatherPrefs(page, { location: PARIS, unit: 'F', mode: 'manual' });
			await page.route('https://api.open-meteo.com/**', route => route.fulfill({ json: {
				current: { time: Math.floor(Date.now() / 1000), temperature_2m: weather.temperature, weather_code: weather.code, wind_speed_10m: weather.wind }
			} }));
			await queueDelivery(page);
			await page.goto('/home');
			const scene = delivery(page);
			await expect(scene).toBeVisible();
			await expect(page.locator('body')).toHaveAttribute('data-time', time);
			await expect(scene).toHaveAttribute('data-wx', weather.theme);
			expect(await scene.getAttribute('aria-modal')).toBeNull();
			await expect(page.locator('.homepage-content')).not.toHaveAttribute('inert', '');
			const rig = weather.theme === 'thunder' ? 'raft' : weather.theme === 'blizzard' ? 'plow' : 'bike';
			for (const candidate of ['bike', 'raft', 'plow']) {
				await expect(scene.locator(`.rig-${candidate}`)).toHaveCSS('display', candidate === rig ? 'block' : 'none');
			}
			for (const [selector, enabled] of [
				['.bolt', weather.theme === 'thunder'], ['.flood', weather.theme === 'thunder'],
				['.drifts', ['snow', 'blizzard'].includes(weather.theme)], ['.cleared', weather.theme === 'blizzard'],
				['.fogs', weather.theme === 'fog'], ['.sun', time === 'day' && ['clear', 'heat'].includes(weather.theme)],
				['.heat', time === 'day' && weather.theme === 'heat'],
				['.acc-rain', weather.theme === 'rain'], ['.acc-snow', weather.theme === 'snow'],
				['.acc-sun', time === 'day' && ['clear', 'heat'].includes(weather.theme)], ['.acc-heat', weather.theme === 'heat'],
				['.acc-fog', time === 'night' || weather.theme === 'fog']
			] as const) {
				await expect(scene.locator(selector)).toHaveCSS('display', enabled ? /^(block|inline)$/ : 'none');
			}
			for (const selector of ['.night-stars', '.night-moon', '.night-copy']) {
				await expect(scene.locator(selector)).toHaveCSS('display', time === 'night' ? /^(block|inline)$/ : 'none');
			}
			const lights = scene.locator('.streetlight');
			await expect(lights).toHaveCount(2);
			for (const light of await lights.all()) {
				await expect(light).toHaveCSS('display', time === 'night' ? 'block' : 'none');
			}
			await expect(scene.locator('.day-copy')).toHaveCSS('display', time === 'day' ? 'block' : 'none');
			if (time === 'day') {
				const expected = await page.evaluate(gradient => {
					const element = document.createElement('div');
					element.style.backgroundImage = gradient;
					document.body.append(element);
					const value = getComputedStyle(element).backgroundImage;
					element.remove();
					return value;
				}, dayBackgrounds[weather.theme]);
				await expect(scene).toHaveCSS('background-image', expected);
			}
			await expect(scene.locator('.rider')).toHaveCSS('animation-name', 'ride');
			await expect(scene.locator('.rider')).toHaveCSS('animation-duration', '4.3s');
			await expect(scene.locator('.rider')).toHaveCSS('animation-play-state', 'running');
			await expect(scene.locator(`.rig-${rig} .throw-arm`)).toHaveCSS('animation-name', 'armthrow');
			await expect(scene.locator('.unfold')).toHaveCSS('animation-name', 'unfoldsheet');
			await scene.evaluate(element => {
				for (const animation of element.getAnimations({ subtree: true })) {
					animation.pause();
					animation.currentTime = 2000;
				}
			});
			await testInfo.attach('delivery', { body: await page.screenshot(), contentType: 'image/png' });
			await skipButton(page).click();
			await expect(scene).toBeHidden();
			await expect(page.locator('.homepage-content')).not.toHaveAttribute('inert', '');
		});
	}
}
