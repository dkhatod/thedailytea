import { expect, test, type Page } from "@playwright/test";

// Use the real SvelteKit loader and fake-api session, not mocked page data.
const EDITION = "/papers/00000000-0000-4000-8000-000000000001/editions/2";
const LOCATION_KEY = "dailytea.weather.location.v1";
const CITY = "Paris, Île-de-France, France";

const delivery = (page: Page) =>
  page.getByRole("dialog", { name: "Today's delivery", exact: true });
const skipButton = (page: Page) =>
  delivery(page).getByRole("button", { name: "Skip →", exact: true });

async function skipEntrance(page: Page) {
  await expect(delivery(page)).toBeVisible();
  await skipButton(page).click();
  await expect(delivery(page)).toBeHidden();
  await expect(page.locator(".homepage-content")).not.toHaveAttribute(
    "inert",
    "",
  );
}

async function openWeather(page: Page) {
  const details = page.locator("details.weather-settings");
  if (
    !(await details.evaluate((element) => (element as HTMLDetailsElement).open))
  ) {
    await details.locator("summary").click();
  }
  await expect(
    page.getByRole("region", { name: "Local weather" }),
  ).toBeVisible();
}

async function expectTheme(page: Page, theme: string) {
  // Both consumers must receive WeatherPanel's callback on the actual homepage.
  await expect(page.locator(".backdrop")).toHaveAttribute(
    "data-weather",
    theme,
  );
  await expect(page.locator(".delivery-scene")).toHaveAttribute(
    "data-wx",
    theme,
  );
}

async function mockWeather(page: Page) {
  const requests = { searches: 0, forecasts: 0, fail: false };
  await page.route("https://geocoding-api.open-meteo.com/**", (route) => {
    requests.searches++;
    return route.fulfill({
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
        ],
      },
    });
  });
  await page.route("https://api.open-meteo.com/**", (route) => {
    requests.forecasts++;
    return requests.fail
      ? route.fulfill({ status: 503, body: "Unavailable" })
      : route.fulfill({
          json: {
            current: {
              temperature_2m: 21,
              weather_code: 61,
              wind_speed_10m: 5,
              time: Math.floor(Date.now() / 1000),
            },
          },
        });
  });
  return requests;
}

async function selectCity(page: Page) {
  const panel = page.getByRole("region", { name: "Local weather" });
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
}

// Keep the obsolete forecast deliverable even after AbortController.abort().
// This exercises the generation guard, not just the browser's transport cancellation.
async function delayedForecast(page: Page) {
  await mockWeather(page);
  await page.addInitScript(() => {
    const fetch = window.fetch.bind(window);
    window.fetch = (input, init) =>
      String(input).startsWith("https://api.open-meteo.com/")
        ? fetch(input, { ...init, signal: undefined })
        : fetch(input, init);
  });
  let arrived!: () => void;
  let release!: () => void;
  let finished!: () => void;
  const pending = new Promise<void>((resolve) => {
    arrived = resolve;
  });
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  const delivered = new Promise<void>((resolve) => {
    finished = resolve;
  });
  let forecasts = 0;
  await page.route("https://api.open-meteo.com/**", async (route) => {
    const first = ++forecasts === 1;
    if (first) {
      arrived();
      await gate;
    }
    await route.fulfill({
      json: {
        current: {
          temperature_2m: first ? 21 : 12,
          weather_code: first ? 61 : 0,
          wind_speed_10m: 5,
          time: Math.floor(Date.now() / 1000),
        },
      },
    });
    if (first) finished();
  });
  return {
    pending,
    release: async () => {
      release();
      await delivered;
      // Let fetch/json and Svelte's DOM update consume the released response.
      await page.waitForTimeout(100);
    },
  };
}

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    { name: "tdt_session", value: "e2e", url: "http://localhost:4173" },
  ]);
});

test("covers and list link to the real latest canonical edition @smoke", async ({
  page,
}) => {
  await page.goto("/home");
  // Dismissing the entrance confirms hydration before changing the view.
  await skipEntrance(page);
  await openWeather(page);
  const covers = page.getByRole("button", { name: "Covers", exact: true });
  const list = page.getByRole("button", { name: "List", exact: true });
  await expect(covers).toHaveAttribute("aria-pressed", "true");
  await expect(list).toHaveAttribute("aria-pressed", "false");
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toHaveAttribute("href", EDITION);
  await expect(
    page.getByRole("link", { name: /Settle in and read/ }),
  ).toHaveAttribute("href", EDITION);
  await list.click();
  await expect(list).toHaveAttribute("aria-pressed", "true");
  await expect(covers).toHaveAttribute("aria-pressed", "false");
  const row = page.getByRole("link", {
    name: /Popup test paper.*Edition No\. 2/,
  });
  await expect(row).toHaveAttribute("href", EDITION);
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toHaveCount(0);
  await covers.click();
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toBeVisible();
  await list.click();
  await row.click();
  await expect(page).toHaveURL(EDITION);
  await expect(
    page.getByText("Second edition lead story", { exact: true }).first(),
  ).toBeVisible();
});

test("primary navigation opens sources", async ({ page }) => {
  await page.goto("/home");
  await skipEntrance(page);
  const nav = page.getByRole("navigation", { name: "Primary", exact: true });
  await expect(
    nav.getByRole("link", { name: "Home", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(
    nav.getByRole("link", { name: "Paper settings", exact: true }),
  ).toHaveAttribute(
    "href",
    "/papers/00000000-0000-4000-8000-000000000001/settings",
  );
  await nav.getByRole("link", { name: "Sources", exact: true }).click();
  await expect(page).toHaveURL("/sources");
  await expect(
    page.getByText("Settings test source", { exact: true }).first(),
  ).toBeVisible();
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
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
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
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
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
  await expect(panel.getByText("21°C", { exact: true })).toHaveCount(0);
  await expectTheme(page, "neutral");
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toHaveAttribute("href", EDITION);
  requests.fail = false;
  await panel
    .getByRole("button", { name: "Retry weather", exact: true })
    .click();
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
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
  await expect(panel.getByText("21°C", { exact: true })).toHaveCount(0);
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
  await expect(panel.getByText("12°C", { exact: true })).toBeVisible();
  await expectTheme(page, "clear");
  await forecast.release();
  await expect(panel.getByText("12°C", { exact: true })).toBeVisible();
  await expect(
    panel.getByText(/London, United Kingdom · Observed/),
  ).toBeVisible();
  await expect(panel.getByText("21°C", { exact: true })).toHaveCount(0);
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
      .getByText("21°C", { exact: true }),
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
  await expect(panel.getByText("21°C", { exact: true })).toBeVisible();
  await expect(change).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(input).toBeFocused();
});

test("fullscreen delivery covers the viewport with bottom skip and an inert homepage", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  await expect(delivery(page)).toHaveAttribute("aria-modal", "true");
  await expect(page.locator(".homepage-content")).toHaveAttribute("inert", "");
  const bounds = await delivery(page).boundingBox();
  expect(bounds).toEqual({ x: 0, y: 0, width: 1280, height: 800 });
  await expect(delivery(page)).toHaveCSS("position", "fixed");
  const skip = await skipButton(page).boundingBox();
  expect(skip).not.toBeNull();
  expect(skip!.y).toBeGreaterThan(700);
  expect(skip!.y + skip!.height).toBeLessThanOrEqual(800);
  // inert must prevent programmatic focus as well as pointer/keyboard access.
  await page
    .locator('.homepage-content a[href="/sources"]')
    .first()
    .evaluate((element) => (element as HTMLElement).focus());
  expect(
    await page
      .locator(".homepage-content")
      .evaluate((element) => element.contains(document.activeElement)),
  ).toBe(false);
  await skipEntrance(page);
  await expect(
    page.getByRole("button", { name: /Replay delivery/ }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "List", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("delivery preserves original rider, throw and unfold keyframe timing", async ({
  page,
}) => {
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  const expected = [
    [".rider", "ride", "4.3s", "0s"],
    [".rig-bike .throw-arm", "armthrow", "4.3s", "0s"],
    [".roll:nth-child(1)", "throw", "1.15s", "2.5s"],
    [".roll:nth-child(2)", "throw", "1.15s", "2.66s"],
    [".roll:nth-child(3)", "throw", "1.15s", "2.82s"],
    [".unfold", "unfoldsheet", "1.7s", "3s"],
  ];
  for (const [selector, name, duration, delay] of expected) {
    const element = page.locator(`.delivery-scene ${selector}`);
    await expect(element).toHaveCSS("animation-name", name);
    await expect(element).toHaveCSS("animation-duration", duration);
    await expect(element).toHaveCSS("animation-delay", delay);
  }
  const frames = await page
    .locator(".delivery-scene .rider")
    .evaluate((element) => {
      const animation = element.getAnimations()[0];
      return (animation.effect as KeyframeEffect)
        .getKeyframes()
        .map((frame) => frame.offset);
    });
  expect(frames).toEqual([0, 0.46, 0.6, 1]);
  const unfold = await page
    .locator(".delivery-scene .unfold")
    .evaluate((element) =>
      (element.getAnimations()[0].effect as KeyframeEffect)
        .getKeyframes()
        .map((frame) => frame.offset),
    );
  expect(unfold).toEqual([0, 0.28, 0.38, 0.66, 1]);
});

test("delivery naturally unfolds at 4.7 seconds then fades for 0.7 seconds", async ({
  page,
}) => {
  await page.clock.install();
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  await page.clock.pauseAt(new Date());
  await page.clock.runFor(4600);
  await expect(page.locator(".delivery-scene")).not.toHaveClass(/done/);
  await expect(page.locator(".homepage-content")).toHaveAttribute("inert", "");
  await page.clock.runFor(100);
  await expect(page.locator(".delivery-scene")).toHaveClass(/done/);
  await expect(page.locator(".delivery-scene")).toHaveCSS(
    "transition-duration",
    "0.7s, 0.7s",
  );
  await expect(page.locator(".homepage-content")).toHaveAttribute("inert", "");
  await page.clock.runFor(700);
  await expect(page.locator(".homepage-content")).not.toHaveAttribute(
    "inert",
    "",
  );
  await expect(delivery(page)).toBeHidden();
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "List", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("each home visit, reload and same-route navigation starts a fresh entrance", async ({
  page,
}) => {
  await page.goto("/home");
  await skipEntrance(page);
  await page.reload();
  await skipEntrance(page);
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "Sources", exact: true })
    .click();
  await expect(page).toHaveURL("/sources");
  await page.goto("/home");
  await skipEntrance(page);
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "Home", exact: true })
    .click();
  await skipEntrance(page);
});

test("Tab stays on skip, Escape and keyboard skip restore focus to the homepage", async ({
  page,
}) => {
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(skipButton(page)).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(skipButton(page)).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(skipButton(page)).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(delivery(page)).toBeHidden();
  await expect(
    page.getByRole("heading", { name: "The Daily Tea", exact: true }),
  ).toBeFocused();
  await page.reload();
  await expect(delivery(page)).toBeVisible();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(delivery(page)).toBeHidden();
  await expect(
    page.getByRole("heading", { name: "The Daily Tea", exact: true }),
  ).toBeFocused();
});

test("reduced motion bypasses the entrance entirely", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/home");
  // A working hydrated view toggle proves this is not just the pre-mount state.
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "List", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
  await expect(delivery(page)).toBeHidden();
  await expect(page.locator(".delivery-scene")).not.toHaveClass(/play/);
  await expect(page.locator(".homepage-content")).not.toHaveAttribute(
    "inert",
    "",
  );
  await expect(
    page.getByRole("button", { name: /Replay delivery/ }),
  ).toHaveCount(0);
  await openWeather(page);
  await expect(page.getByLabel("City name")).toBeVisible();
});

test.describe("homepage without JavaScript", () => {
  test.use({ javaScriptEnabled: false });
  test("the entrance does not block the canonical edition or sources", async ({
    page,
  }) => {
    await page.goto("/home");
    await expect(delivery(page)).toBeHidden();
    await expect(page.locator(".homepage-content")).not.toHaveAttribute(
      "inert",
      "",
    );
    const cover = page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    });
    await expect(cover).toBeVisible();
    await expect(cover).toHaveAttribute("href", EDITION);
    await expect(page.locator("details.weather-settings")).not.toHaveAttribute(
      "open",
      "",
    );
    await cover.click();
    await expect(page).toHaveURL(EDITION);
    await page.goto("/home");
    await page
      .getByRole("navigation", { name: "Primary" })
      .getByRole("link", { name: "Sources", exact: true })
      .click();
    await expect(page).toHaveURL("/sources");
  });
});
