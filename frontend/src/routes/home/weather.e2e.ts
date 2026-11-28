import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { CITY, EDITION, LATEST, LOCATION_KEY, UNIT_KEY, backdropCases, delayedForecast, expectTheme, iconPaths, mockWeather, openWeather, selectCity, skipEntrance } from './homepage-support';

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    { name: "tdt_session", value: "e2e", url: PREVIEW_URL },
  ]);
});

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
  expect(
    await page.evaluate(
      (key) => JSON.parse(localStorage.getItem(key) ?? "null"),
      LOCATION_KEY,
    ),
  ).toEqual({ version: 1, label: CITY, latitude: 48.86, longitude: 2.35 });
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
  await expectTheme(page, "rain");
  expect(requests.forecasts).toBe(2);
  expect(requests.searches).toBe(1);
  await panel
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await expectTheme(page, "neutral");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBeNull();
  await page.reload();
  await skipEntrance(page);
  await openWeather(page);
  await expect(
    panel.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
  expect(requests.forecasts).toBe(2);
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
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: {
        getCurrentPosition: (
          _success: PositionCallback,
          failure?: PositionErrorCallback,
        ) =>
          failure?.({
            code: 1,
            message: "Denied",
            PERMISSION_DENIED: 1,
            POSITION_UNAVAILABLE: 2,
            TIMEOUT: 3,
          }),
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
  await expectTheme(page, "neutral");
  expect(requests.searches + requests.forecasts).toBe(0);
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBeNull();
  await selectCity(page);
  await expectTheme(page, "rain");
});

test("clearing a pending forecast cannot restore weather or storage", async ({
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
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBeNull();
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
  expect(
    await page.evaluate(
      (key) => JSON.parse(localStorage.getItem(key) ?? "null"),
      LOCATION_KEY,
    ),
  ).toEqual({
    version: 1,
    label: "London, United Kingdom",
    latitude: 51.51,
    longitude: -0.13,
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
  const requests = await mockWeather(page);
  await page.setViewportSize({ width: 1440, height: 1000 });
  await page.addInitScript(
    ({ key, city }) =>
      localStorage.setItem(
        key,
        JSON.stringify({
          version: 1,
          label: city,
          latitude: 48.86,
          longitude: 2.35,
        }),
      ),
    { key: LOCATION_KEY, city: CITY },
  );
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
  const storedLocation = await page.evaluate(
    (key) => localStorage.getItem(key),
    LOCATION_KEY,
  );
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
  expect(
    await page.evaluate((key) => localStorage.getItem(key), UNIT_KEY),
  ).toBe("C");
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
  expect(
    await page.evaluate((key) => localStorage.getItem(key), UNIT_KEY),
  ).toBe("F");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBe(storedLocation);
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
  expect(requests.forecasts).toBe(2);
  await panel
    .getByRole("button", { name: "Clear location", exact: true })
    .click();
  await expect(chip).toHaveAccessibleName("Local weather: set location");
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), LOCATION_KEY),
  ).toBeNull();
  expect(
    await page.evaluate((key) => localStorage.getItem(key), UNIT_KEY),
  ).toBe("C");
  await page.locator("summary.wxchip").click();
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "My Sources", exact: true })
    .click();
  await expect(page).toHaveURL("/sources");
  await page.goBack();
  await expect(page).toHaveURL("/home");
  await openWeather(page);
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  await expect(
    panel.getByText("A little weather with your paper?", { exact: true }),
  ).toBeVisible();
  expect(requests.forecasts).toBe(2);
  await page.reload();
  await openWeather(page);
  await expect(celsius).toHaveAttribute("aria-pressed", "true");
  expect(requests.forecasts).toBe(2);
  // A newly selected place still uses the independently remembered unit.
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
  await expect(chip).toHaveAccessibleName(
    `Local weather: 21°C, Light rain, ${CITY}. Change location`,
  );
  expect(requests.forecasts).toBe(3);
});

for (const weather of backdropCases) {
  test(`${weather.theme} backdrop: viewport layers, palette, pause and reduced motion`, async ({
    page,
    browserName,
  }) => {
    await page.setViewportSize({ width: 1440, height: 1000 });
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.addInitScript(
      ({ key, city }) =>
        localStorage.setItem(
          key,
          JSON.stringify({
            version: 1,
            label: city,
            latitude: 48.86,
            longitude: 2.35,
          }),
        ),
      { key: LOCATION_KEY, city: CITY },
    );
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
    await expectTheme(page, weather.theme);
    const backdrop = page.locator(".backdrop");
    const newsstand = page.locator(".newsstand");
    await expect(newsstand).toHaveAttribute("data-weather", weather.theme);
    expect(
      await newsstand.evaluate((element) =>
        getComputedStyle(element).getPropertyValue("--home-paper").trim(),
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
