import { expect, test, type Page } from "@playwright/test";

// Use the real SvelteKit loader and fake-api session, not mocked page data.
const EDITION = "/papers/00000000-0000-4000-8000-000000000001/editions/2";
const LOCATION_KEY = "dailytea.weather.location.v1";
const UNIT_KEY = "dailytea.weather.unit.v1";
const PAPER_ID = "00000000-0000-4000-8000-000000000001";
const viewKey = (number: number) =>
  `tdt-edition-view-v1:${encodeURIComponent(PAPER_ID)}:${number}`;

async function expectCoverStatus(page: Page, status: string) {
  await expect(page.locator(".cover .stamp")).toHaveText(status);
  await expect(
    page
      .getByRole("complementary", { name: "Edition details" })
      .getByRole("status"),
  ).toHaveText(status);
}

async function returnFromReader(page: Page) {
  await page
    .getByRole("navigation", { name: "Edition tools", exact: true })
    .getByRole("link", { name: "The Daily Tea", exact: true })
    .click();
  await expect(page).toHaveURL("/home");
}
const CITY = "Paris, Île-de-France, France";

const delivery = (page: Page) =>
  page.getByRole("dialog", { name: "Today's delivery", exact: true });
const skipButton = (page: Page) =>
  delivery(page).getByRole("button", { name: "Skip →", exact: true });

// Simulate the one-shot post-auth marker; do not mock the home loader.
async function queueDelivery(page: Page) {
  await page.context().addCookies([
    {
      name: "tdt_pending_delivery",
      value: "1",
      domain: "localhost",
      path: "/home",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
}

async function skipEntrance(page: Page) {
  await expect(page.locator('.greeting')).toContainText('Good ');
  if (await page.locator(".delivery-scene").count()) {
    await expect(delivery(page)).toBeVisible();
    await skipButton(page).click();
    await expect(delivery(page)).toBeHidden();
  } else {
    // Verify a live client control before typing into the weather form.
    const list = page.getByRole("button", { name: "List", exact: true });
    await list.click();
    await expect(list).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Covers", exact: true }).click();
    await expect(
      page.getByRole("button", { name: "Covers", exact: true }),
    ).toHaveAttribute("aria-pressed", "true");
  }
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
  if (await page.locator(".delivery-scene").count()) {
    await expect(page.locator(".delivery-scene")).toHaveAttribute(
      "data-wx",
      theme,
    );
  }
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
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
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
  // First Home entry in this tab plays even with an existing session.
  await skipEntrance(page);
  await expect(delivery(page)).toBeHidden();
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

test("greeting and summary share the reader local day across midnight", async ({ browser }) => {
  const context = await browser.newContext({ timezoneId: "America/Los_Angeles", baseURL: "http://localhost:4173" });
    await context.addCookies([{ name: "tdt_session", value: "e2e", url: "http://localhost:4173" }]);
  const page = await context.newPage();
  try {
    await page.clock.install({ time: new Date("2026-10-13T06:59:30Z") });
    await page.goto("/home");
    await skipEntrance(page);
    await expect(page.locator("h1#papers")).toHaveText("Good night, reader");
    // Edition 1 is on the second API page and was composed on local October 12.
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 1 new, 0 quiet");
    await page.clock.runFor(60_000);
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 1 new, 0 quiet");
    await page.clock.setSystemTime(new Date("2026-10-14T12:00:00Z"));
    await page.clock.runFor(60_000);
    await expect(page.locator("h1#papers")).toHaveText("Good morning, reader");
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 0 new, 0 quiet");
  } finally {
    await context.close();
  }
});

test("New today starts New today in covers, list and mobile; hovering and prefetch do not mark it", async ({
  page,
}) => {
  await page.goto("/home");
  await skipEntrance(page);
  await expect(
    page.getByRole("heading", { name: /^Good (morning|afternoon|evening|night), reader$/ }),
  ).toBeVisible();
  await expectCoverStatus(page, "New today");
  const prefetched = page.waitForResponse(
    (response) =>
      response.url().includes(`${EDITION}/__data.json`) && response.ok(),
  );
  await page
    .getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    })
    .hover();
  await prefetched;
  await expect(page).toHaveURL("/home");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), viewKey(2)),
  ).toBeNull();
  await expectCoverStatus(page, "New today");
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("New today");
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(page.locator(".list .chip")).toBeVisible();
  await expect(page.locator(".list .chip")).toHaveText("New today");
  await page.getByRole("button", { name: "Covers", exact: true }).click();
  await expectCoverStatus(page, "New today");
  await expect(page.locator(".cover .stamp")).toBeVisible();
  expect(
    await page.evaluate((key) => localStorage.getItem(key), viewKey(2)),
  ).toBeNull();
});

test("actually opening latest edition marks Read without finishing and persists through home and reload", async ({
  page,
}) => {
  await page.goto("/home");
  await expectCoverStatus(page, "New today");
  await page
    .getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    })
    .click();
  await expect(page).toHaveURL(EDITION);
  await expect(
    page.getByText("Second edition lead story", { exact: true }).first(),
  ).toBeVisible();
  await expect
    .poll(() => page.evaluate((key) => localStorage.getItem(key), viewKey(2)))
    .toBe("1");
  // Return immediately, with no completion gesture or scroll to the edition's end.
  await returnFromReader(page);
  await expectCoverStatus(page, "Read");
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("Read");
  await page.setViewportSize({ width: 375, height: 812 });
  await expect(page.locator(".list .chip")).toBeVisible();
  await page.reload();
  await expectCoverStatus(page, "Read");
  await expect(page.locator(".cover .stamp")).toBeVisible();
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("Read");
});

test("opening older edition 1 alone leaves latest edition 2 New today", async ({
  page,
}) => {
  await page.goto(`/papers/${PAPER_ID}/editions/1`);
  await expect(
    page.getByText("First edition lead story", { exact: true }).first(),
  ).toBeVisible();
  await expect
    .poll(() => page.evaluate((key) => localStorage.getItem(key), viewKey(1)))
    .toBe("1");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), viewKey(2)),
  ).toBeNull();
  await returnFromReader(page);
  await expectCoverStatus(page, "New today");
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("New today");
});

test("failed reader navigation does not record a view", async ({ page }) => {
  const response = await page.goto(`/papers/${PAPER_ID}/editions/999`);
  expect(response?.status()).toBe(404);
  expect(
    await page.evaluate(() =>
      Object.keys(localStorage).filter((key) =>
        key.startsWith("tdt-edition-view-v1:"),
      ),
    ),
  ).toEqual([]);
  await page.goto("/home");
  await expectCoverStatus(page, "New today");
});

test("blocked browser storage shows Status unavailable without blocking navigation", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.addInitScript(() =>
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      get() {
        throw new DOMException("Blocked for test", "SecurityError");
      },
    }),
  );
  await page.goto("/home");
  await expectCoverStatus(page, "Status unavailable");
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("Status unavailable");
  await page.locator(".list .row").click();
  await expect(page).toHaveURL(EDITION);
  await expect(
    page.getByText("Second edition lead story", { exact: true }).first(),
  ).toBeVisible();
  await returnFromReader(page);
  await expectCoverStatus(page, "Status unavailable");
  expect(errors).toEqual([]);
});

test("malformed edition marker reports Status unavailable rather than Read", async ({
  page,
}) => {
  await page.addInitScript(
    (key) => localStorage.setItem(key, "not-a-view-marker"),
    viewKey(2),
  );
  await page.goto("/home");
  await expectCoverStatus(page, "Status unavailable");
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(page.locator(".list .chip")).toHaveText("Status unavailable");
});

test("opening edition in another tab updates the existing homepage through storage", async ({
  page,
  context,
}) => {
  await page.goto("/home");
  await expectCoverStatus(page, "New today");
  const reader = await context.newPage();
  try {
    await reader.goto(EDITION);
    await expect(
      reader.getByText("Second edition lead story", { exact: true }).first(),
    ).toBeVisible();
    await expect
      .poll(() =>
        reader.evaluate((key) => localStorage.getItem(key), viewKey(2)),
      )
      .toBe("1");
    // Do not reload or bring home to front: the storage event must refresh it.
    await expectCoverStatus(page, "Read");
    await page.getByRole("button", { name: "List", exact: true }).click();
    await expect(page.locator(".list .chip")).toHaveText("Read");
  } finally {
    await reader.close();
  }
});

test("primary navigation opens sources", async ({ page }) => {
  await page.goto("/home");
  await skipEntrance(page);
  const brand = page.getByRole("banner").getByRole("link", { name: "The Daily Tea" });
  expect(await brand.evaluate((element) => getComputedStyle(element).fontFamily)).toContain("Playfair Display");
  const nav = page.getByRole("navigation", { name: "Primary", exact: true });
  await expect(nav.getByRole("link")).toHaveText(["Home", "My Sources", "Archive", "Profile", "Paper settings"]);
  await expect(page.getByRole("banner").getByRole("link", { name: "Open local weather settings" })).toHaveCount(0);
  await expect(page.locator('.newsstand').getByRole('link', { name: 'Paper settings', exact: true })).toHaveCount(0);
  await expect(page.getByText('Make time for a little tea.', { exact: true })).toHaveCount(0);
  await expect(page.getByText('Your world, on paper. Nothing more than you asked for.', { exact: true })).toHaveCount(0);
  await expect(page.locator('.mastbar .dateline details.weather-settings')).toHaveCount(1);
  await expect(page.locator('.newsstand details.weather-settings, .newsstand header')).toHaveCount(0);
  const rules = page.locator('.masthead > .hair');
  await expect(rules).toHaveCount(2);
  await expect(rules.first()).toHaveCSS('height', '1px');
  await expect(rules.last()).toHaveCSS('height', '1px');
  expect(await rules.first().evaluate(el => getComputedStyle(el).backgroundColor)).toBe(
    await rules.last().evaluate(el => getComputedStyle(el).backgroundColor));
  const navBox = (await nav.boundingBox())!;
  expect((await rules.first().boundingBox())!.y).toBeLessThan(navBox.y);
  expect((await rules.last().boundingBox())!.y).toBeGreaterThanOrEqual(navBox.y + navBox.height);
  const surface = await page.locator(".newsstand").boundingBox();
  expect(surface?.y).toBe(0);
  await expect(page.locator(".mastbar")).toHaveCSS("background-color", "rgba(0, 0, 0, 0)");
  const centers = await Promise.all([brand, nav].map(async (element) => {
    const box = await element.boundingBox();
    if (!box) throw new Error("The shared mastbar element has no layout box");
    return box.x + box.width / 2;
  }));
  const viewportWidth = page.viewportSize()?.width;
  if (viewportWidth === undefined) throw new Error("The browser viewport has no width");
  for (const center of centers) expect(Math.abs(center - viewportWidth / 2)).toBeLessThan(1);
  await expect(
    nav.getByRole("link", { name: "Home", exact: true }),
  ).toHaveAttribute("aria-current", "page");
  await expect(
    nav.getByRole("link", { name: "Paper settings", exact: true }),
  ).toHaveAttribute(
    "href",
    "/papers/00000000-0000-4000-8000-000000000001/settings",
  );
  await nav.getByRole("link", { name: "My Sources", exact: true }).click();
  await expect(page).toHaveURL("/sources");
  await expect(page.locator('details.weather-settings')).toHaveCount(0);
  await expect(page.getByRole("banner").getByRole("link", { name: "The Daily Tea" })).toBeVisible();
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
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toHaveAttribute("href", EDITION);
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

// Values are provider-native Celsius and km/h, independent of the display unit.
const backdropCases = [
  {
    theme: "clear",
    code: 0,
    temperature: 21,
    wind: 5,
    paper: "#f6f2ea",
    clouds: 0,
    particles: 0,
    fog: 0,
    leaves: 0,
    snow: 0,
  },
  {
    theme: "cloudy",
    code: 3,
    temperature: 21,
    wind: 5,
    paper: "#eeebe4",
    clouds: 5,
    particles: 0,
    fog: 0,
    leaves: 0,
    snow: 0,
  },
  {
    theme: "rain",
    code: 61,
    temperature: 21,
    wind: 5,
    paper: "#eeebe4",
    clouds: 5,
    particles: 80,
    fog: 0,
    leaves: 0,
    snow: 0,
  },
  {
    theme: "snow",
    code: 73,
    temperature: -2,
    wind: 5,
    paper: "#f1f4f5",
    clouds: 0,
    particles: 60,
    fog: 0,
    leaves: 0,
    snow: 1,
  },
  {
    theme: "fog",
    code: 45,
    temperature: 10,
    wind: 5,
    paper: "#eeeee8",
    clouds: 0,
    particles: 0,
    fog: 3,
    leaves: 0,
    snow: 0,
  },
  {
    theme: "wind",
    code: 0,
    temperature: 21,
    wind: 45,
    paper: "#efede5",
    clouds: 3,
    particles: 26,
    fog: 0,
    leaves: 12,
    snow: 0,
  },
  {
    theme: "thunder",
    code: 95,
    temperature: 21,
    wind: 5,
    paper: "#e8e8e3",
    clouds: 6,
    particles: 140,
    fog: 0,
    leaves: 0,
    snow: 0,
  },
  {
    theme: "blizzard",
    code: 73,
    temperature: -2,
    wind: 55,
    paper: "#f1f4f5",
    clouds: 0,
    particles: 170,
    fog: 0,
    leaves: 0,
    snow: 1,
  },
  {
    theme: "heat",
    code: 0,
    temperature: 35,
    wind: 5,
    paper: "#f6e6c8",
    clouds: 0,
    particles: 0,
    fog: 0,
    leaves: 0,
    snow: 0,
  },
];

const iconPaths: Record<string, string[]> = {
  clear: [
    "M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5",
  ],
  heat: ["M12 3v11", "M16 6h3M16 9h2"],
  thunder: [
    "M7 13a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 13z",
    "M12 13l-2 4h3l-2 4",
  ],
  snow: ["M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9"],
  blizzard: ["M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9", "M2 12h3M19 12h3"],
  fog: ["M4 9h16M6 13h12M4 17h16"],
  wind: ["M3 9h11a3 3 0 10-3-3M3 14h15a3 3 0 11-3 3"],
  rain: [
    "M7 14a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 14z",
    "M8 17l-1 3M12 17l-1 3M16 17l-1 3",
  ],
  cloudy: ["M7 18a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 18z"],
};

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
        name: "Read Popup test paper, edition 2",
        exact: true,
      })
      .click();
    await expect(page).toHaveURL(EDITION);
  });
}

for (const weather of backdropCases.filter(({ theme }) =>
  ["clear", "thunder", "blizzard"].includes(theme),
)) {
  test(`${weather.theme} post-auth delivery uses only the matching bicycle, raft or plow rig`, async ({
    page,
  }) => {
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
    await queueDelivery(page);
    await page.goto("/home");
    await expect(delivery(page)).toBeVisible();
    await expectTheme(page, weather.theme);
    const selected =
      weather.theme === "thunder"
        ? "rig-raft"
        : weather.theme === "blizzard"
          ? "rig-plow"
          : "rig-bike";
    for (const rig of ["rig-bike", "rig-raft", "rig-plow"]) {
      await expect(page.locator(`.delivery-scene .${rig}`)).toHaveCSS(
        "display",
        rig === selected ? "block" : "none",
      );
    }
    await expect(page.locator(`.delivery-scene .${selected}`)).toBeVisible();
    await skipEntrance(page);
    await expect(
      page.getByRole("link", {
        name: "Read Popup test paper, edition 2",
        exact: true,
      }),
    ).toHaveAttribute("href", EDITION);
  });
}

test("fullscreen delivery covers the viewport with bottom skip and an inert homepage", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await queueDelivery(page);
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  await expect(delivery(page)).toHaveAttribute("aria-modal", "true");
  await expect(page.locator(".homepage-content")).toHaveAttribute("inert", "");
  await expect(page.locator('.mastbar')).toHaveAttribute('inert', '');
  await page.locator('.mastbar summary.wxchip').evaluate(el => (el as HTMLElement).focus());
  expect(await page.locator('.mastbar').evaluate(el => el.contains(document.activeElement))).toBe(false);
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
  await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
  await expect(
    page.getByRole("button", { name: /Replay delivery/ }),
  ).toHaveCount(0);
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "List", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test('leaving during delivery does not leave the masthead or returning Home inert', async ({ page }) => {
  await page.goto('/sources');
  await queueDelivery(page);
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Home', exact: true }).click();
  await expect(delivery(page)).toBeVisible();
  await expect(page.locator('.mastbar')).toHaveAttribute('inert', '');
  await page.goBack();
  await expect(page).toHaveURL('/sources');
  await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Home', exact: true }).click();
  await expect(page.locator('.homepage-content')).not.toHaveAttribute('inert', '');
  await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
  await expect(page.locator('.mastbar summary.wxchip')).toHaveCount(1);
});

test("delivery preserves original rider, throw and unfold keyframe timing", async ({
  page,
}) => {
  await queueDelivery(page);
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

test('delivery paints above the entire masthead and reveals it through the existing fade', async ({ page }) => {
  await page.goto('/home');
  await expect(delivery(page)).toBeVisible();
  await expect(page.locator('.mastbar')).toHaveAttribute('inert', '');
  await expect(page.locator('.delivery-scene')).toHaveCSS('opacity', '1');
  const order = await page.evaluate(() => {
    const mastbar = document.querySelector<HTMLElement>('.mastbar')!;
    const brand = document.querySelector<HTMLElement>('.mastbar .brand')!;
    const bounds = brand.getBoundingClientRect();
    // Include inert masthead links in hit testing for this synchronous paint-order probe.
    // Restore inertness before yielding; no user interaction can occur in between.
    mastbar.inert = false;
    try {
      const stack = document.elementsFromPoint(bounds.x + bounds.width / 2, bounds.y + bounds.height / 2);
      return { scene: stack.findIndex(el => el.classList.contains('delivery-scene')), brand: stack.indexOf(brand) };
    } finally { mastbar.inert = true; }
  });
  expect(order.scene).toBeGreaterThanOrEqual(0);
  expect(order.brand).toBeGreaterThan(order.scene);
  await page.keyboard.press('Tab');
  await expect(skipButton(page)).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.locator('.delivery-scene')).toHaveClass(/done/);
  await expect(page.locator('.delivery-scene')).toHaveCSS('transition-duration', '0.7s, 0.7s');
  await expect(delivery(page)).toBeHidden();
  await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
  await expect(page.locator('.mastbar .brand')).toBeVisible();
  await expect(page.locator('.greeting')).toBeFocused();
});

for (const reducedMotion of ['no-preference', 'reduce'] as const) {
  test(`pending hydration hides the masthead only when delivery motion is allowed: ${reducedMotion}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion });
    let release!: () => void;
    const gate = new Promise<void>(resolve => { release = resolve; });
    await page.route('**/_app/immutable/**', async route => {
      if (route.request().resourceType() === 'script') await gate;
      await route.continue();
    });
    try {
      await page.goto('/home', { waitUntil: 'commit' });
      await expect(page.locator('.newsstand')).toHaveAttribute('data-delivery-pending', 'true');
      const visibility = reducedMotion === 'reduce' ? 'visible' : 'hidden';
      await expect(page.locator('.mastbar')).toHaveCSS('visibility', visibility);
      await expect(page.locator('.homepage-content')).toHaveCSS('visibility', visibility);
    } finally { release(); }
    await expect(page.locator('.newsstand')).toHaveAttribute('data-delivery-pending', 'false');
    if (reducedMotion === 'reduce') {
      await expect(delivery(page)).toBeHidden();
      await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
    } else {
      await expect(delivery(page)).toBeVisible();
      await skipEntrance(page);
    }
    await expect(page.locator('.mastbar .brand')).toBeVisible();
  });
}

test("delivery naturally unfolds at 4.7 seconds then fades for 0.7 seconds", async ({
  page,
}) => {
  await page.clock.install();
  await queueDelivery(page);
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
  await expect(page.locator('.mastbar')).toHaveAttribute('inert', '');
  await page.clock.runFor(700);
  await expect(page.locator(".homepage-content")).not.toHaveAttribute(
    "inert",
    "",
  );
  await expect(delivery(page)).toBeHidden();
  await expect(page.locator('.mastbar')).not.toHaveAttribute('inert', '');
  await expect(page.locator('.mastbar .brand')).toBeVisible();
  await page.getByRole("button", { name: "List", exact: true }).click();
  await expect(
    page.getByRole("button", { name: "List", exact: true }),
  ).toHaveAttribute("aria-pressed", "true");
});

test("post-auth delivery marker is consumed once, not replayed by Home, reload or back", async ({
  page,
}) => {
  await queueDelivery(page);
  await page.goto("/home");
  await expect(delivery(page)).toBeVisible();
  expect(
    (await page.context().cookies()).some(
      (cookie) => cookie.name === "tdt_pending_delivery",
    ),
  ).toBe(false);
  await skipEntrance(page);
  await page.reload();
  await expect(page.locator(".delivery-scene")).toHaveCount(0);
  await skipEntrance(page);
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "Home", exact: true })
    .click();
  await expect(page.locator(".delivery-scene")).toHaveCount(0);
  await page
    .getByRole("navigation", { name: "Primary" })
    .getByRole("link", { name: "My Sources", exact: true })
    .click();
  await expect(page).toHaveURL("/sources");
  await page.goBack();
  await expect(page).toHaveURL("/home");
  await expect(page.locator(".delivery-scene")).toHaveCount(0);
  await page.goto("/home");
  await expect(page.locator(".delivery-scene")).toHaveCount(0);
  await skipEntrance(page);
});

test('signed-in first entry plays once per tab, including entry through another route', async ({ page, context }) => {
  await page.goto('/sources');
  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Home', exact: true }).click();
  await expect(delivery(page)).toBeVisible();
  await skipEntrance(page);
  await page.getByRole('link', { name: 'Read Popup test paper, edition 2', exact: true }).click();
  await returnFromReader(page);
  await expect(page.locator('.greeting')).toContainText('Good ');
  await expect(page.locator('.delivery-scene')).toHaveCount(0);
  await page.reload();
  await skipEntrance(page);
  await expect(page.locator('.delivery-scene')).toHaveCount(0);
  const fresh = await context.newPage();
  await fresh.goto('/home');
  await expect(delivery(fresh)).toBeVisible();
  await skipEntrance(fresh);
  await fresh.close();
  await queueDelivery(page);
  await page.reload();
  await expect(delivery(page)).toBeVisible();
  await skipEntrance(page);
  await page.reload();
  await skipEntrance(page);
  await expect(page.locator('.delivery-scene')).toHaveCount(0);
});

test('reduced-motion first entry is consumed, not deferred until motion returns', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/home');
  await expect(page.locator('.greeting')).toContainText('Good ');
  await expect(delivery(page)).toBeHidden();
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.reload();
  await skipEntrance(page);
  await expect(page.locator('.delivery-scene')).toHaveCount(0);
});

test("Tab stays on skip, Escape and keyboard skip restore focus to the homepage", async ({
  page,
}) => {
  await queueDelivery(page);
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
    page.getByRole("heading", { name: /^Good (morning|afternoon|evening|night), reader$/ }),
  ).toBeFocused();
  await queueDelivery(page);
  await page.reload();
  await expect(delivery(page)).toBeVisible();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(delivery(page)).toBeHidden();
  await expect(
    page.getByRole("heading", { name: /^Good (morning|afternoon|evening|night), reader$/ }),
  ).toBeFocused();
});

test("reduced motion bypasses the entrance entirely", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await queueDelivery(page);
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
    await queueDelivery(page);
    await page.goto("/home");
    await expect(delivery(page)).toBeHidden();
    await expect(page.locator('.mastbar .dateline summary.wxchip')).toHaveText('Local weather · Set location');
    await expect(page.locator('.newsstand details.weather-settings')).toHaveCount(0);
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
      .getByRole("link", { name: "My Sources", exact: true })
      .click();
    await expect(page).toHaveURL("/sources");
  });
});
