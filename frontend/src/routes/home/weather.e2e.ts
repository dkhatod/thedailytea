import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test, type Page } from '@playwright/test';
import { CITY, EDITION, LATEST, LOCATION_KEY, UNIT_KEY, PAPER_ID, PARIS, backdropCases, delayedForecast, expectTheme, iconPaths, mockDayAppearance, mockWeather, mockWeatherPrefs, openWeather, selectCity, skipEntrance } from './homepage-support';

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    { name: "tdt_session", value: "e2e", url: PREVIEW_URL },
  ]);
});
async function discardCachedForecast(page: Page) {
  await page.evaluate(() => sessionStorage.removeItem('dailytea.weather.session.v1'));
}


test("weather is opt-in, explicitly selected, remembered and cleared on the homepage", async ({
  page,
}) => {
  const requests = await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  await expect(
    page.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
  await expectTheme(page, "neutral");
  expect(requests.searches + requests.forecasts).toBe(0);
  const panel = page.getByRole("region", { name: "Local weather" });
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await expect(
    panel.getByRole("button", { name: CITY, exact: true }),
  ).toBeVisible();
  expect(requests.searches).toBe(1);
  expect(requests.forecasts).toBe(0);
  await expectTheme(page, "neutral");
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expectTheme(page, "rain");
  await expect.poll(() => requests.account.preferences.location).toEqual(PARIS);
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expectTheme(page, "rain");
  expect(requests.searches).toBe(1);
  await panel
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await expectTheme(page, "neutral");
  await expect.poll(() => requests.account.preferences.location).toBeNull();
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  await expect(
    panel.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
});

test('legacy browser weather is not imported or uploaded', async ({ page }) => {
  const requests = await mockWeather(page);
  await page.addInitScript(({ locationKey, unitKey, location }) => {
    localStorage.setItem(locationKey, JSON.stringify(location));
    localStorage.setItem(unitKey, 'C');
  }, { locationKey: LOCATION_KEY, unitKey: UNIT_KEY, location: PARIS });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await expect(page.getByRole('button', { name: 'Fahrenheit' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByLabel('City name')).toBeEnabled();
  expect(requests.account.writes).toBe(0);
  expect(requests.account.preferences).toEqual({ location: null, unit: 'F' });
  expect(requests.forecasts).toBe(0);
});

test('account weather survives a new session and is isolated from another account', async ({ browser }) => {
  const token = `weather-${Date.now()}`;
  const first = await browser.newContext();
  const second = await browser.newContext();
  const other = await browser.newContext();
  try {
    for (const [context, suffix] of [[first, ''], [second, '-again'], [other, '-b']] as const) {
      await context.addCookies([{ name: 'tdt_session', value: token + suffix, url: 'http://localhost:4173' }]);
    }
    const firstRead = await first.request.get('http://localhost:4173/api/weather/prefs');
    const firstEtag = firstRead.headers()['etag'];
    const firstPrefs = await firstRead.json();
    expect(firstPrefs).toMatchObject({ saved: false, preferences: { location: null, unit: 'F' } });
    const save = await first.request.put('http://localhost:4173/api/weather/prefs', {
      headers: { origin: 'http://localhost:4173', 'if-none-match': '*' }, data: { location: PARIS, unit: 'C' }
    });
    expect(save.status()).toBe(200);
    const restored = await second.request.get('http://localhost:4173/api/weather/prefs');
    const restoredEtag = restored.headers()['etag'];
    const restoredPrefs = await restored.json();
    expect(restoredPrefs).toMatchObject({ saved: true, preferences: { location: PARIS, unit: 'C' } });
    expect(restoredEtag).not.toBe(firstEtag);
    const restoredPage = await second.newPage();
    await restoredPage.route('https://api.open-meteo.com/**', route => route.fulfill({ json: {
      current: { temperature_2m: 21, weather_code: 61, wind_speed_10m: 5, time: Math.floor(Date.now() / 1000) }
    } }));
    await restoredPage.goto('http://localhost:4173/home');
    await expect(restoredPage.locator('summary.wxchip')).toContainText('21°C · Light rain');
    const isolated = await other.request.get('http://localhost:4173/api/weather/prefs');
    expect(await isolated.json()).toMatchObject({ saved: false, preferences: { location: null, unit: 'F' } });
    const clear = await second.request.put('http://localhost:4173/api/weather/prefs', {
      headers: { origin: 'http://localhost:4173', 'if-match': restoredEtag }, data: { location: null, unit: 'C' }
    });
    expect(clear.status()).toBe(200);
    expect(await (await first.request.get('http://localhost:4173/api/weather/prefs')).json()).toMatchObject({ saved: true, preferences: { location: null, unit: 'C' } });
  } finally {
    await Promise.all([first.close(), second.close(), other.close()]);
  }
});

test('logging out removes the account weather cache from the login page', async ({ page }) => {
  await mockWeather(page, { location: PARIS, unit: 'F', mode: 'manual' });
  await page.goto('/sources');
  await expect(page.locator('summary.wxchip')).toContainText('70°F');
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).not.toBeNull();
  expect(await page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).toContain('test-user');
  expect(await page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).toContain('48.86');
  await page.unroute('**/api/weather/prefs');
  await page.getByRole('button', { name: 'Log out', exact: true }).click();
  await expect(page).toHaveURL('/login');
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).toBeNull();
  await expect(page.getByText(CITY, { exact: false })).toHaveCount(0);
});

test('a fresh login page purges weather without waiting for the API', async ({ page }) => {
  await mockWeather(page, { location: PARIS, unit: 'F', mode: 'manual' });
  await page.goto('/sources');
  await expect(page.locator('summary.wxchip')).toContainText('70°F');
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).not.toBeNull();
  const { promise, resolve } = Promise.withResolvers<void>();
  await page.route('**/api/weather/prefs', async (route) => {
    await promise;
    await route.fulfill({ status: 503, json: { code: 'unavailable' } }).catch(() => {});
  });
  await page.goto('/login', { waitUntil: 'domcontentloaded' });
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).toBeNull();
  resolve();
});

test('an expired session removes the cached place without a logout navigation', async ({ page }) => {
  await mockWeather(page, { location: PARIS, unit: 'F', mode: 'manual' });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await expect(page.locator('summary.wxchip')).toContainText('70°F');
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).not.toBeNull();
  await page.route('**/api/weather/prefs', (route) => route.fulfill({ status: 401, json: { code: 'session_expired' } }));
  await page.evaluate(() => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage('expired-session');
    channel.close();
  });
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('dailytea.weather.session.v1'))).toBeNull();
  await expect(page.locator('summary.wxchip')).toHaveAccessibleName('Local weather: set location');
});

test('a session conflict clears the displayed place and never retries the choice', async ({ page }) => {
  const requests = await mockWeather(page);
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await selectCity(page);
  await expect.poll(() => requests.account.preferences.location).toEqual(PARIS);
  let attempts = 0;
  await page.route('**/api/weather/prefs', async (route) => {
    if (route.request().method() === 'PUT') {
      attempts++;
      await route.fulfill({ status: 412, json: { code: 'precondition_failed' } });
    } else {
      await route.continue();
    }
  });
  const panel = page.getByRole('region', { name: 'Local weather' });
  await panel.getByRole('button', { name: 'Celsius', exact: true }).click();
  await expect(panel.getByText('Your account session changed or expired. Weather changes were not saved. Reload to continue.')).toBeVisible();
  await expect(panel.getByText(CITY, { exact: false })).toHaveCount(0);
  await expect(page.locator('summary.wxchip')).toHaveAccessibleName('Local weather: set location');
  await panel.getByRole('button', { name: 'Fahrenheit', exact: true }).click();
  expect(attempts).toBe(1);
});

test('another tab invalidates a pending old-account weather read', async ({ page, context }) => {
  const requests = await mockWeather(page, { location: PARIS, unit: 'F' });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  const other = await context.newPage();
  await other.goto('/home');
  const panel = page.getByRole('region', { name: 'Local weather' });
  await expect(panel.getByText(CITY, { exact: false })).toBeVisible();
  await expect(page.locator('summary.wxchip')).toContainText('70°F');

  const { promise, resolve } = Promise.withResolvers<void>();
  let started = false;
  let hold = true;
  const forecastCount = requests.forecasts;
  await page.route('**/api/weather/prefs', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    if (hold) {
      hold = false;
      started = true;
      await promise;
      await route.fulfill({ json: { user_id: 'a', saved: true, preferences: { location: PARIS, unit: 'F', mode: 'manual' } }, headers: { etag: '"weather-a"' } }).catch(() => {});
      return;
    }
    return route.fulfill({ json: { user_id: 'b', saved: false, preferences: { location: null, unit: 'F', mode: 'manual' } }, headers: { etag: '"weather-b"' } });
  });
  const signal = async (value: string) => other.evaluate((id) => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage(id);
    channel.close();
  }, value);
  await signal('old-session-refresh');
  await expect.poll(() => started).toBe(true);
  await page.evaluate(() => {
    document.documentElement.dataset.weatherSignal = '';
    const onSignal = (event: StorageEvent) => {
      if (event.key !== 'dailytea.weather.session-changed') return;
      document.documentElement.dataset.weatherSignal = 'changed';
      window.removeEventListener('storage', onSignal);
    };
    window.addEventListener('storage', onSignal);
  });
  await context.addCookies([{ name: 'tdt_session', value: 'e2e-b', url: 'http://localhost:4173' }]);
  await other.reload();
  await expect.poll(() => page.evaluate(() => document.documentElement.dataset.weatherSignal)).toBe('changed');
  await expect(panel.getByRole('button', { name: 'Fahrenheit', exact: true })).toBeEnabled();
  await expect(panel.getByText('A little weather with your paper?')).toBeVisible();
  await expect(page.locator('summary.wxchip')).toHaveAccessibleName('Local weather: set location');
  resolve();
  expect(requests.forecasts).toBe(forecastCount);
  await other.close();
});

test('a switched account cannot reuse the prior account forecast at the same place', async ({ page, context }) => {
  await mockWeather(page, { location: PARIS, unit: 'F', mode: 'manual' });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await expectTheme(page, 'rain');
  const { promise, resolve } = Promise.withResolvers<void>();
  let newForecasts = 0;
  await page.route('https://api.open-meteo.com/**', async (route) => {
    newForecasts++;
    await promise;
    await route.fulfill({ json: {
      current: { temperature_2m: 21, weather_code: 0, wind_speed_10m: 5, time: Math.floor(Date.now() / 1000) }
    } });
  });
  await page.route('**/api/weather/prefs', (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    return route.fulfill({ json: {
      user_id: 'reader-b', saved: true,
      preferences: { location: PARIS, unit: 'F', mode: 'manual' }
    }, headers: { etag: '"weather-reader-b"' } });
  });
  await context.addCookies([{ name: 'tdt_session', value: 'e2e-b', url: 'http://localhost:4173' }]);
  await page.evaluate(() => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage('switch-to-reader-b');
    channel.close();
  });
  await expect.poll(() => newForecasts).toBe(1);
  await expectTheme(page, 'neutral');
  await expect(page.locator('summary.wxchip')).toHaveAccessibleName('Local weather: set location');
  resolve();
  await expectTheme(page, 'clear');
});

test("weather provider failure resets both homepage themes without blocking the edition", async ({
  page,
}) => {
  const requests = await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  await selectCity(page);
  await expectTheme(page, "rain");
  requests.fail = true;
  await discardCachedForecast(page);
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  await expect(panel.getByText(/Current weather is unavailable/)).toBeVisible();
  await expect(panel.getByText("70°F", { exact: true })).toHaveCount(0);
  await expectTheme(page, "neutral");
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 3",
      exact: true,
    }),
  ).toHaveAttribute("href", LATEST);
  requests.fail = false;
  await panel
    .getByRole("button", { name: "Retry weather", exact: true })
    .click();
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expectTheme(page, "rain");
});

test("denied location stays neutral and permits manual city search", async ({
  page,
}) => {
  const requests = await mockWeather(page);
  // Deterministic denial across engines; never requests the machine's location.
  let requestedOptions: PositionOptions | undefined;
  await page.exposeFunction('recordLocationOptions', (options: PositionOptions) => {
    requestedOptions = options;
  });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (
          _success: PositionCallback,
          failure?: PositionErrorCallback,
          options?: PositionOptions,
        ) => {
          void (window as unknown as { recordLocationOptions: (options?: PositionOptions) => Promise<void> }).recordLocationOptions(options);
          failure?.({
            code: 1,
            message: "Denied",
            PERMISSION_DENIED: 1,
            POSITION_UNAVAILABLE: 2,
            TIMEOUT: 3,
          });
        },
      },
    });
  });
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  await page
    .getByRole("button", { name: "Use my location", exact: true })
    .click();
  await expect(page.getByText(/permission was denied/)).toBeVisible();
  await expect.poll(() => requestedOptions).toEqual({ enableHighAccuracy: true, maximumAge: 0, timeout: 10000 });
  await expectTheme(page, "neutral");
  expect(requests.searches + requests.forecasts).toBe(0);
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBeNull();
  await selectCity(page);
  await expectTheme(page, "rain");
});

test("device location resolves and persists a city without waiting for the forecast", async ({ page, context }) => {
  const forecast = await delayedForecast(page);
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 48.8566, longitude: 2.3522 });
  let lookup: URL | undefined;
  await page.route('https://api.bigdatacloud.net/data/reverse-geocode-client**', (route) => {
    lookup = new URL(route.request().url());
    return route.fulfill({ json: { city: 'Paris', principalSubdivision: 'Île-de-France' } });
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await page.getByRole('button', { name: 'Use my location', exact: true }).click();
  await forecast.pending;
  await expect.poll(() => forecast.account.preferences.location).toEqual({
    version: 1, label: 'Paris, Île-de-France', latitude: 48.86, longitude: 2.35,
  });
  expect(lookup?.searchParams.get('latitude')).toBe('48.86');
  expect(lookup?.searchParams.get('longitude')).toBe('2.35');
  await forecast.release();
  const panel = page.getByRole('region', { name: 'Local weather' });
  await expect(panel.getByText(/Paris, Île-de-France · Observed/)).toBeVisible();
  expect(forecast.account.preferences.mode).toBe('device');
  await context.setGeolocation({ latitude: 40.7128, longitude: -74.006 });
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  await expect.poll(() => forecast.account.preferences.location?.latitude).toBe(40.71);
  expect(forecast.account.preferences.location?.longitude).toBe(-74.01);
  await expect(panel.getByText(/Paris, Île-de-France · Observed/)).toBeVisible();
});

test('manual restore never requests device location', async ({ page }) => {
  await mockWeather(page, { location: PARIS, unit: 'F', mode: 'manual' });
  await page.addInitScript(() => {
    (window as unknown as { locationCalls: number }).locationCalls = 0;
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: () => { (window as unknown as { locationCalls: number }).locationCalls++; } } });
  });

  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await expect(page.getByText(/Paris, Île-de-France, France · Observed/)).toBeVisible();
  expect(await page.evaluate(() => (window as unknown as { locationCalls: number }).locationCalls)).toBe(0);
});

test('denied device restore uses the saved place', async ({ page }) => {
  const requests = await mockWeather(page, { location: PARIS, unit: 'C', mode: 'device' });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (_success: unknown, fail: () => void) => fail() } });
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await expect(page.getByText(/Showing your saved location instead/)).toBeVisible();
  await expect(page.getByText(/Paris, Île-de-France, France · Observed/)).toBeVisible();
  expect(requests.account.writes).toBe(0);
});

test('session refresh does not repeat device lookup or reuse the previous account place', async ({ page }) => {
  const requests = await mockWeather(page, { location: PARIS, unit: 'F', mode: 'device' });
  await page.addInitScript(() => {
    sessionStorage.setItem('weather-location-calls', '0');
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (_success: unknown, fail: () => void) => {
      sessionStorage.setItem('weather-location-calls', String(Number(sessionStorage.getItem('weather-location-calls')) + 1));
      fail();
    } } });
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole('region', { name: 'Local weather' });
  await expect(panel.getByText(/Showing your saved location instead/)).toBeVisible();
  await expect(panel.getByText(/Paris, Île-de-France, France · Observed/)).toBeVisible();
  let reads = 0;
  let switched = false;
  await page.route('**/api/weather/prefs', async (route) => {
    if (route.request().method() !== 'GET') return route.fallback();
    reads++;
    if (!switched) return route.fallback();
    return route.fulfill({ json: {
      user_id: 'b', saved: true,
      preferences: { location: { version: 1, label: 'London', latitude: 51.51, longitude: -0.13 }, unit: 'F', mode: 'device' }
    }, headers: { etag: '"weather-device-b"' } });
  });
  for (const signal of ['same-session-1', 'same-session-2']) {
    const before = reads;
    await page.evaluate((value) => {
      const channel = new BroadcastChannel('dailytea.weather.session-changed');
      channel.postMessage(value);
      channel.close();
    }, signal);
    await expect.poll(() => reads).toBeGreaterThan(before);
    await expect(panel.getByRole('button', { name: 'Fahrenheit', exact: true })).toBeEnabled();
    await expect(panel.getByText(/Paris, Île-de-France, France · Observed/)).toBeVisible();
  }
  expect(await page.evaluate(() => sessionStorage.getItem('weather-location-calls'))).toBe('1');
  expect(requests.account.writes).toBe(0);
  switched = true;
  await page.evaluate(() => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage('different-session');
    channel.close();
  });
  await expect(panel.getByText(/London · Observed/)).toBeVisible();
  await expect(panel.getByText(/Paris, Île-de-France, France/)).toHaveCount(0);
  expect(await page.evaluate(() => sessionStorage.getItem('weather-location-calls'))).toBe('2');
  const before = reads;
  await page.evaluate(() => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage('same-session-b');
    channel.close();
  });
  await expect.poll(() => reads).toBeGreaterThan(before);
  await expect(panel.getByRole('button', { name: 'Fahrenheit', exact: true })).toBeEnabled();
  await expect(panel.getByText(/London · Observed/)).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('weather-location-calls'))).toBe('2');
});

test('an explicit device selection is not repeated by session refresh', async ({ page }) => {
  const requests = await mockWeather(page);
  await page.addInitScript(() => {
    sessionStorage.setItem('weather-location-calls', '0');
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (success: PositionCallback) => {
      sessionStorage.setItem('weather-location-calls', String(Number(sessionStorage.getItem('weather-location-calls')) + 1));
      const position = { coords: { latitude: 48.86, longitude: 2.35 } } as GeolocationPosition;
      success(position);
    } } });
  });
  let reverseCalls = 0;
  await page.route('https://api.bigdatacloud.net/data/reverse-geocode-client**', (route) => {
    reverseCalls++;
    return route.fulfill({ json: { city: 'Paris', principalSubdivision: 'Île-de-France' } });
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole('region', { name: 'Local weather' });
  await panel.getByRole('button', { name: 'Use my location', exact: true }).click();
  await expect.poll(() => requests.account.preferences.location?.label).toBe('Paris, Île-de-France');
  await expect.poll(() => requests.account.writes).toBeGreaterThanOrEqual(2);
  const writes = requests.account.writes;
  let reads = 0;
  await page.route('**/api/weather/prefs', (route) => {
    if (route.request().method() === 'GET') reads++;
    return route.fallback();
  });
  await page.evaluate(() => {
    const channel = new BroadcastChannel('dailytea.weather.session-changed');
    channel.postMessage('same-session-after-explicit-choice');
    channel.close();
  });
  await expect.poll(() => reads).toBeGreaterThan(0);
  await expect(panel.getByRole('button', { name: 'Fahrenheit', exact: true })).toBeEnabled();
  await expect(panel.getByText(/Paris, Île-de-France · Observed/)).toBeVisible();
  expect(await page.evaluate(() => sessionStorage.getItem('weather-location-calls'))).toBe('1');
  expect(reverseCalls).toBe(1);
  expect(requests.account.writes).toBe(writes);
});

test('clear ignores a late device restore callback', async ({ page }) => {
  const requests = await mockWeather(page, { location: PARIS, unit: 'F', mode: 'device' });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'geolocation', { value: { getCurrentPosition: (success: PositionCallback) => { (window as unknown as { completeLocation: PositionCallback }).completeLocation = success; } } });
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await page.getByRole('button', { name: 'Clear location', exact: true }).click();
  await expect.poll(() => requests.account.preferences).toEqual({ location: null, unit: 'F', mode: 'manual' });
  await page.evaluate(() => (window as unknown as { completeLocation: PositionCallback }).completeLocation({ coords: { latitude: 40, longitude: -74 } } as GeolocationPosition));
  await expect(page.getByText('A little weather with your paper?', { exact: true })).toBeVisible();
  expect(requests.account.preferences.location).toBeNull();
});

test("reverse lookup failure keeps the forecast and persists a neutral location name", async ({ page, context }) => {
  const requests = await mockWeather(page);
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 48.8566, longitude: 2.3522 });
  await page.route('https://api.bigdatacloud.net/data/reverse-geocode-client**', (route) =>
    route.fulfill({ status: 500, body: 'Unavailable' }),
  );
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await page.getByRole('button', { name: 'Use my location', exact: true }).click();
  const panel = page.getByRole('region', { name: 'Local weather' });
  await expect(panel.getByText('70°F', { exact: true })).toBeVisible();
  await expect(panel.getByText(/Your selected area · Observed/)).toBeVisible();
  await expect.poll(() => requests.account.preferences.location).toEqual({
    version: 1, label: 'Your selected area', latitude: 48.86, longitude: 2.35,
  });
});

test("clearing a location prevents a late reverse lookup from restoring it", async ({ page, context }) => {
  const requests = await mockWeather(page);
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 48.8566, longitude: 2.3522 });
  await page.addInitScript(() => {
    const originalFetch = window.fetch.bind(window);
    window.fetch = (input, init) => String(input).startsWith('https://api.bigdatacloud.net/')
      ? originalFetch(input, { ...init, signal: undefined })
      : originalFetch(input, init);
  });
  let arrived!: () => void;
  let release!: () => void;
  const pending = new Promise<void>((resolve) => { arrived = resolve; });
  const released = new Promise<void>((resolve) => { release = resolve; });
  let finished!: () => void;
  const completed = new Promise<void>((resolve) => { finished = resolve; });
  await page.route('https://api.bigdatacloud.net/data/reverse-geocode-client**', async (route) => {
    arrived();
    await released;
    await route.fulfill({ json: { city: 'Paris', principalSubdivision: 'Île-de-France' } });
    finished();
  });
  await page.goto('/home');
  await skipEntrance(page);
  await openWeather(page);
  await page.getByRole('button', { name: 'Use my location', exact: true }).click();
  await pending;
  const panel = page.getByRole('region', { name: 'Local weather' });
  await panel.getByRole('button', { name: 'Clear location', exact: true }).click();
  await expect.poll(() => requests.account.preferences.location).toBeNull();
  release();
  await completed;
  await expect(panel.getByText('A little weather with your paper?', { exact: true })).toBeVisible();
  await expect(panel.getByText(/Paris, Île-de-France/)).toHaveCount(0);
  await expect.poll(() => requests.account.preferences.location).toBeNull();
});

test("clearing a pending forecast cannot restore weather or account location", async ({
  page,
}) => {
  const forecast = await delayedForecast(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await forecast.pending;
  await expect(panel.getByText(/Looking up weather/)).toBeVisible();
  await panel
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await forecast.release();
  await expectTheme(page, "neutral");
  await expect(panel.getByText("70°F", { exact: true })).toHaveCount(0);
  await expect(
    panel.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
  await expect.poll(() => forecast.account.preferences.location).toBeNull();
});

test("a late forecast for A cannot overwrite selected city B", async ({
  page,
}) => {
  const forecast = await delayedForecast(page);
  await page.route("https://geocoding-api.open-meteo.com/**", (route) =>
    route.fulfill({
      json: {
        results: [
          {
            id: 1,
            name: "Paris",
            admin1: "Île-de-France",
            country: "France",
            latitude: 48.8566,
            longitude: 2.3522,
          },
          {
            id: 2,
            name: "London",
            country: "United Kingdom",
            latitude: 51.5074,
            longitude: -0.1278,
          },
        ],
      },
    }),
  );
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await forecast.pending;
  await panel
    .getByRole("button", { name: "Change location", exact: true })
    .click();
  await panel.getByLabel("City name").fill("London");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel
    .getByRole("button", { name: "London, United Kingdom", exact: true })
    .click();
  await expect(panel.getByText("54°F", { exact: true })).toBeVisible();
  await expectTheme(page, "clear");
  await forecast.release();
  await expect(panel.getByText("54°F", { exact: true })).toBeVisible();
  await expect(
    panel.getByText(/London, United Kingdom · Observed/),
  ).toBeVisible();
  await expect(panel.getByText("70°F", { exact: true })).toHaveCount(0);
  await expectTheme(page, "clear");
  await expect.poll(() => forecast.account.preferences.location).toEqual({
    version: 1, label: 'London, United Kingdom', latitude: 51.51, longitude: -0.13,
  });
});

test("pausing backdrop effects keeps the weather observation visible", async ({
  page,
}) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  await selectCity(page);
  const effects = page.locator(".backdrop .cloud, .backdrop .particle");
  await expect(effects.first()).toBeVisible();
  await expect(effects.first()).toHaveCSS("animation-play-state", "running");
  const pause = page.getByRole("button", {
    name: "Pause weather animation",
    exact: true,
  });
  await pause.focus();
  await page.keyboard.press("Enter");
  const resume = page.getByRole("button", {
    name: "Resume weather animation",
    exact: true,
  });
  await expect(resume).toBeFocused();
  for (const effect of await effects.all()) {
    await expect(effect).toHaveCSS("animation-play-state", "paused");
  }
  await expect(
    page
      .getByRole("region", { name: "Local weather" })
      .getByText("70°F", { exact: true }),
  ).toBeVisible();
  await expectTheme(page, "rain");
  await page.keyboard.press("Enter");
  await expect(pause).toBeFocused();
  for (const effect of await effects.all()) {
    await expect(effect).toHaveCSS("animation-play-state", "running");
  }
});

test("weather keyboard selection and change preserve useful focus", async ({
  page,
  browserName,
}) => {
  await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  const input = panel.getByLabel("City name");
  await input.fill("Paris");
  await input.press("Enter");
  const result = panel.getByRole("button", { name: CITY, exact: true });
  await expect(result).toBeVisible();
  await expect(input).toBeFocused();
  // WebKit on macOS uses Option-Tab to include buttons in keyboard navigation.
  const tab =
    browserName === "webkit" && process.platform === "darwin"
      ? "Alt+Tab"
      : "Tab";
  await page.keyboard.press(tab);
  await expect(
    panel.getByRole("button", { name: "Search", exact: true }),
  ).toBeFocused();
  await page.keyboard.press(tab);
  await expect(result).toBeFocused();
  await page.keyboard.press("Enter");
  const change = panel.getByRole("button", {
    name: "Change location",
    exact: true,
  });
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expect(change).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(input).toBeFocused();
});

test("saved weather appears in the closed top-right chip and fits a mobile viewport", async ({
  page,
}) => {
  const requests = await mockWeather(page, { location: PARIS, unit: 'F' });
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.goto("/home");
  await skipEntrance(page);
  const details = page.locator("details.weather-settings");
  const chip = details.locator("summary.wxchip");
  await expect(chip).toHaveAccessibleName(
    `Local weather: 70°F, Light rain, ${CITY}. Change location`,
  );
  await expect(chip).toContainText("70°F · Light rain");
  await expect(chip).not.toContainText(CITY);
  await expect(chip.locator("svg")).toBeVisible();
  await expect(details).not.toHaveAttribute("open", "");
  await expect(
    page.getByRole("region", { name: "Local weather" }),
  ).toBeHidden();
  await expectTheme(page, "rain");
  expect(requests.forecasts).toBe(1);
  expect(requests.searches).toBe(0);
  const bounds = (await chip.boundingBox())!;
  const dateline = (await page.locator(".mastbar .dateline").boundingBox())!;
  expect(bounds.x).toBeGreaterThan(720);
  expect(
    Math.abs(bounds.x + bounds.width - dateline.x - dateline.width),
  ).toBeLessThanOrEqual(2);
  expect(bounds.y).toBeGreaterThanOrEqual(dateline.y);
  expect(bounds.y + bounds.height).toBeLessThanOrEqual(
    dateline.y + dateline.height,
  );
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(chip).toBeVisible();
  const mobile = (await chip.boundingBox())!;
  expect(mobile.x).toBeGreaterThanOrEqual(0);
  expect(mobile.x + mobile.width).toBeLessThanOrEqual(375);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  const toolbar = (await page.locator('.editions-toolbar').boundingBox())!;
  const lowerRule = (await page.locator('.masthead > .hair').last().boundingBox())!;
  expect(toolbar.y).toBeGreaterThan(lowerRule.y + lowerRule.height);
  await chip.focus();
  await page.keyboard.press('Enter');
  await expect(details).toHaveAttribute('open', '');
  const popover = (await page.locator('.weather-popover').boundingBox())!;
  expect(popover.x).toBeGreaterThanOrEqual(0);
  expect(popover.x + popover.width).toBeLessThanOrEqual(375);
  await expect(page.locator(".location-meta")).toContainText(CITY);
  await expect(page.locator(".location-meta")).toBeVisible();
  await page
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await expect(chip).toHaveAccessibleName("Local weather: set location");
  await expect(chip).toHaveText("Local weather · Set location");
  await expect(chip).not.toContainText(CITY);
  await expectTheme(page, "neutral");
  await selectCity(page);
  await expect(chip).toContainText("70°F · Light rain");
  requests.fail = true;
  await discardCachedForecast(page);
  await page.reload();
  await openWeather(page);
  await expect(page.getByText(/Current weather is unavailable/)).toBeVisible();
  await expect(chip).toHaveAccessibleName("Local weather: set location");
  await expect(chip).toHaveText("Local weather · Set location");
  await expect(chip).not.toContainText(CITY);
  await expectTheme(page, "neutral");
});

test("temperature defaults to Fahrenheit and keyboard toggles update panel and chip without fetching", async ({
  page,
  browserName,
}) => {
  const requests = await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  const group = panel.getByRole("group", {
    name: "Temperature unit",
    exact: true,
  });
  const fahrenheit = group.getByRole("button", {
    name: "Fahrenheit",
    exact: true,
  });
  const celsius = group.getByRole("button", { name: "Celsius", exact: true });
  await expect(fahrenheit).toHaveAttribute("aria-pressed", "true");
  await expect(celsius).toHaveAttribute("aria-pressed", "false");
  expect(requests.forecasts + requests.searches).toBe(0);
  await selectCity(page);
  const chip = page.locator("summary.wxchip");
  await expect(chip).toContainText("70°F · Light rain");
  await expect(chip).toHaveAccessibleName(
    `Local weather: 70°F, Light rain, ${CITY}. Change location`,
  );
  await expect.poll(() => requests.account.preferences.location).toEqual(PARIS);
  // Enter/Space exercise the native buttons; Tab must reach the other segment.
  await fahrenheit.focus();
  await page.keyboard.press(
    browserName === "webkit" && process.platform === "darwin"
      ? "Alt+Tab"
      : "Tab",
  );
  await expect(celsius).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(celsius).toBeFocused();
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  await expect(fahrenheit).toHaveAttribute("aria-pressed", "false");
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
  await expect(panel.getByText("70°F", { exact: true })).toHaveCount(0);
  await expect(chip).toContainText("21°C · Light rain");
  await expect(chip).toHaveAccessibleName(
    `Local weather: 21°C, Light rain, ${CITY}. Change location`,
  );
  await expect.poll(() => requests.account.preferences.unit).toBe('C');
  expect(requests.forecasts).toBe(1);
  expect(requests.searches).toBe(1);
  await page.keyboard.press(
    browserName === "webkit" && process.platform === "darwin"
      ? "Alt+Shift+Tab"
      : "Shift+Tab",
  );
  await expect(fahrenheit).toBeFocused();
  await page.keyboard.press("Space");
  await expect(fahrenheit).toHaveAttribute("aria-pressed", "true");
  await expect(celsius).toHaveAttribute("aria-pressed", "false");
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expect(chip).toContainText("70°F · Light rain");
  await expect(chip).toHaveAccessibleName(
    `Local weather: 70°F, Light rain, ${CITY}. Change location`,
  );
  await expect.poll(() => requests.account.preferences.unit).toBe('F');
  expect(requests.account.preferences.location).toEqual(PARIS);
  expect(requests.forecasts).toBe(1);
  expect(requests.searches).toBe(1);
});

test("temperature preference persists through reload and navigation independently of location", async ({
  page,
}) => {
  const requests = await mockWeather(page);
  await page.goto("/home");
  await skipEntrance(page);
  await openWeather(page);
  await selectCity(page);
  const panel = page.getByRole("region", { name: "Local weather" });
  const celsius = panel
    .getByRole("group", { name: "Temperature unit", exact: true })
    .getByRole("button", { name: "Celsius", exact: true });
  await celsius.click();
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
  await page.reload();
  const chip = page.locator("summary.wxchip");
  await expect(chip).toContainText("21°C · Light rain");
  await openWeather(page);
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  const forecastsBeforeClear = requests.forecasts;
  await panel
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await expect(chip).toHaveAccessibleName("Local weather: set location");
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  await expect.poll(() => requests.account.preferences).toEqual({ location: null, unit: 'C', mode: 'manual' });
  await page.locator("summary.wxchip").click();
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "My Sources", exact: true })
    .click();
  await expect(page).toHaveURL(`/papers/${PAPER_ID}/sources`);
  await page.goBack();
  await expect(page).toHaveURL("/home");
  await openWeather(page);
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  await expect(
    panel.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
  expect(requests.forecasts).toBe(forecastsBeforeClear);
  await page.reload();
  await openWeather(page);
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  expect(requests.forecasts).toBe(forecastsBeforeClear);
  // A newly selected place still uses the independently remembered unit.
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
  await expect(chip).toHaveAccessibleName(
    `Local weather: 21°C, Light rain, ${CITY}. Change location`,
  );
  expect(requests.forecasts).toBeGreaterThan(forecastsBeforeClear);
});

for (const weather of backdropCases) {
  test(`${weather.theme} backdrop: viewport layers, palette, pause and reduced motion`, async ({
    page,
    browserName,
  }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await mockWeatherPrefs(page, { location: PARIS, unit: 'F' });
    await mockDayAppearance(page);
    await page.route("https://api.open-meteo.com/**", (route) =>
      route.fulfill({
        json: {
          current: {
            temperature_2m: weather.temperature,
            weather_code: weather.code,
            wind_speed_10m: weather.wind,
            time: Math.floor(Date.now() / 1000),
          },
        },
      }),
    );
    await page.goto("/home");
    await expect(page.locator("body")).toHaveAttribute("data-time", "day");
    await expectTheme(page, weather.theme);
    const backdrop = page.locator(".backdrop");
    const newsstand = page.locator(".newsstand");
    await expect(newsstand).toHaveAttribute("data-weather", weather.theme);
    expect(
      await newsstand.evaluate((element) =>
        getComputedStyle(element).getPropertyValue("--weather-paper").trim(),
      ),
    ).toBe(weather.paper);
    await expect(backdrop.locator(".wash")).not.toHaveCSS(
      "background-image",
      "none",
    );
    await expect(backdrop).toHaveCSS("position", "fixed");
    await expect(backdrop).toHaveCSS("z-index", "0");
    await expect(page.locator(".page")).toHaveCSS("z-index", "2");
    await expect(backdrop).toHaveAttribute("aria-hidden", "true");
    await expect(backdrop.locator(".cloud")).toHaveCount(weather.clouds);
    await expect(backdrop.locator(".particle")).toHaveCount(weather.particles);
    await expect(backdrop.locator(".fogband")).toHaveCount(weather.fog);
    await expect(backdrop.locator(".leaf")).toHaveCount(weather.leaves);
    await expect(backdrop.locator(".ground-snow")).toHaveCount(weather.snow);
    const icon = page.locator("summary.wxchip svg");
    await expect(icon).toBeVisible();
    expect(
      await icon
        .locator("path")
        .evaluateAll((paths) => paths.map((path) => path.getAttribute("d"))),
    ).toEqual(iconPaths[weather.theme]);
    await expect(icon.locator("circle")).toHaveCount(
      ["clear", "heat"].includes(weather.theme) ? 1 : 0,
    );
    if (["rain", "thunder", "snow", "blizzard"].includes(weather.theme)) {
      const durations = await backdrop
        .locator(".particle")
        .evaluateAll((elements) =>
          elements.map((element) =>
            parseFloat(getComputedStyle(element).animationDuration),
          ),
        );
      const [minimum, maximum] =
        weather.theme === "snow"
          ? [7, 13]
          : weather.theme === "blizzard"
            ? [1.4, 3]
            : [0.55, 1];
      expect(Math.min(...durations)).toBeGreaterThanOrEqual(minimum);
      expect(Math.max(...durations)).toBeLessThanOrEqual(maximum);
      expect(new Set(durations).size).toBeGreaterThan(10);
      await expect(backdrop.locator(".particle").first()).toHaveCSS(
        "animation-name",
        weather.theme === "snow"
          ? /(?:^|-)weather-snow$/
          : weather.theme === "blizzard"
            ? /(?:^|-)weather-blow$/
            : /(?:^|-)weather-fall$/,
      );
    }
    if (weather.snow) {
      await expect(backdrop.locator(".ground-snow")).toHaveCSS(
        "height",
        weather.theme === "blizzard" ? "120px" : "70px",
      );
    }
    if (weather.theme === "blizzard") {
      const lastTransform = await backdrop
        .locator(".particle")
        .first()
        .evaluate(
          (element) =>
            (element.getAnimations()[0].effect as KeyframeEffect)
              .getKeyframes()
              .at(-1)?.transform,
        );
      // Chromium resolves viewport units here; WebKit preserves their spelling.
      // Both describe the original -45vw, +110vh diagonal at 1440 × 1000.
      expect([
        "translate(-648px, 1100px)",
        "translate(-45vw, 110vh)",
      ]).toContain(lastTransform);
    }
    if (weather.theme === "wind") {
      expect(
        await backdrop
          .locator(".leaf")
          .evaluateAll(
            (elements) =>
              new Set(
                elements.map(
                  (element) => getComputedStyle(element).backgroundColor,
                ),
              ).size,
          ),
      ).toBe(3);
    }
    const lightning = backdrop.locator(".lightning, .lightning-glow");
    await expect(lightning).toHaveCount(weather.theme === "thunder" ? 2 : 0);
    if (weather.theme === "thunder") {
      for (const layer of await lightning.all()) {
        await expect(layer).toHaveCSS("animation-duration", "9s");
        await expect(layer).toHaveCSS(
          "animation-timing-function",
          "ease-in-out",
        );
        const offsets = await layer.evaluate((element) =>
          (element.getAnimations()[0].effect as KeyframeEffect)
            .getKeyframes()
            .map((frame) => frame.offset),
        );
        expect(offsets).toEqual([0, 0.55, 0.76, 1]);
      }
    }
    expect(
      await backdrop
        .locator("*")
        .evaluateAll((elements) =>
          elements.every(
            (element) => getComputedStyle(element).pointerEvents === "none",
          ),
        ),
    ).toBe(true);
    await expect(backdrop).toHaveCSS("pointer-events", "none");
    const effects = backdrop.locator(
      ".cloud, .particle, .fogband, .leaf, .lightning, .lightning-glow",
    );
    const pause = page.getByRole("button", {
      name: "Pause weather animation",
      exact: true,
    });
    const animated =
      weather.clouds + weather.particles + weather.fog + weather.leaves > 0;
    if (animated) {
      await expect(pause).toHaveCSS("position", "fixed");
      const control = (await pause.boundingBox())!;
      expect(control.x + control.width).toBeGreaterThan(1400);
      expect(control.y + control.height).toBeGreaterThan(970);
      const before = await page.locator(".page").boundingBox();
      await pause.click();
      await expect(backdrop).toHaveAttribute("data-paused", "true");
      expect(
        await effects.evaluateAll((elements) =>
          elements.every(
            (element) =>
              getComputedStyle(element).animationPlayState === "paused",
          ),
        ),
      ).toBe(true);
      expect(await page.locator(".page").boundingBox()).toEqual(before);
      await expect(page.locator("summary.wxchip")).toContainText("°F");
      await page
        .getByRole("button", { name: "Resume weather animation", exact: true })
        .click();
      expect(
        await effects.evaluateAll((elements) =>
          elements.every(
            (element) =>
              getComputedStyle(element).animationPlayState === "running",
          ),
        ),
      ).toBe(true);
    } else {
      await expect(pause).toHaveCount(0);
    }
    if (
      browserName === "chromium" &&
      ["clear", "rain", "snow", "thunder", "blizzard"].includes(weather.theme)
    ) {
      await page.evaluate(() => document.fonts.ready);
      if (["thunder", "blizzard"].includes(weather.theme)) {
        // Capture the storm in motion; thunder's gradual glow peaks at 76%.
        await backdrop.evaluate((element) => {
          for (const animation of element.getAnimations({ subtree: true })) {
            animation.currentTime = 6840;
          }
        });
      }
      await page.screenshot({
        path: `test-results/weather-background-${weather.theme}.png`,
      });
    }
    await page.setViewportSize({ width: 1440, height: 700 });
    await page.evaluate(() =>
      window.scrollTo(0, document.documentElement.scrollHeight),
    );
    expect(await page.evaluate(() => window.scrollY)).toBeGreaterThan(0);
    expect(await backdrop.boundingBox()).toEqual({
      x: 0,
      y: 0,
      width: 1440,
      height: 700,
    });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await expectTheme(page, weather.theme);
    expect(
      await effects.evaluateAll((elements) =>
        elements.every((element) => {
          const style = getComputedStyle(element);
          // Hidden particles may retain a theme-specific animation name;
          // visible clouds/fog must be static, and hidden motifs cannot animate.
          return style.display === "none" || style.animationName === "none";
        }),
      ),
    ).toBe(true);
    expect(
      await backdrop
        .locator(".particle, .leaf, .lightning, .lightning-glow")
        .evaluateAll((elements) =>
          elements.every(
            (element) => getComputedStyle(element).display === "none",
          ),
        ),
    ).toBe(true);
    await expect(pause).toBeHidden();
    await expect(backdrop.locator(".wash")).not.toHaveCSS(
      "background-image",
      "none",
    );
    // Native links must stay usable above every motif, including after scrolling.
    await page
      .getByRole("link", {
        name: "Read Popup test paper, edition 3",
        exact: true,
      })
      .click();
    await expect(page).toHaveURL(LATEST);
  });
}
