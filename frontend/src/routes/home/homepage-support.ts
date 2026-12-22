import { expect, type Page } from '@playwright/test';

// Use the real SvelteKit loader and fake-api session, not mocked page data.
// Simulate the one-shot post-auth marker; do not mock the home loader.
    // Verify a live client control before typing into the weather form.
  // Both consumers must receive WeatherPanel's callback on the actual homepage.
// Keep the obsolete forecast deliverable even after AbortController.abort().
// This exercises the generation guard, not just the browser's transport cancellation.
      // Let fetch/json and Svelte's DOM update consume the released response.
// The fixture list's newest-first order: the curated edition (No. 3) is the
// latest, edition 2 the one before it (see `tests/fake-api.mjs`).
export const LATEST = "/papers/00000000-0000-4000-8000-000000000001/editions/3";
export const EDITION = "/papers/00000000-0000-4000-8000-000000000001/editions/2";

export const LOCATION_KEY = "dailytea.weather.location.v1";

export const UNIT_KEY = "dailytea.weather.unit.v1";

export const PAPER_ID = "00000000-0000-4000-8000-000000000001";

export const viewKey = (number: number) =>
  `tdt-edition-view-v1:${encodeURIComponent(PAPER_ID)}:${number}`;

export async function expectCoverStatus(page: Page, status: string) {
  await expect(page.locator(".cover .stamp")).toHaveText(status);
  await expect(
    page
      .getByRole("complementary", { name: "Edition details" })
      .getByRole("status"),
  ).toHaveText(status);
}

export async function returnFromReader(page: Page) {
  // The legacy reader keeps its masthead links in one "Edition tools" nav; the
  // curated reader draws the same "The Daily Tea" link without a nav around it.
  await expect(page).toHaveURL(/\/papers\/[^/]+\/editions\/\d+$/);
  const inNav = page
    .getByRole("navigation", { name: "Edition tools", exact: true })
    .getByRole("link", { name: "The Daily Tea", exact: true });
  const masthead = (await inNav.count())
    ? inNav
    : page.getByRole("link", { name: "The Daily Tea", exact: true });
  const myPaper = page.getByRole("link", { name: "My paper", exact: true });
  if (await myPaper.count()) await myPaper.click();
  else await masthead.click();
  await expect(page).toHaveURL("/home");
}

export async function mockDayAppearance(page: Page) {
  await page.route('**/api/appearance/prefs', (route) =>
    route.fulfill({ json: { user_id: 'test-user', saved: true, preferences: { time_preference: 'day' } }, headers: { etag: '"appearance-day"' } })
  );
}

export const CITY = "Paris, Île-de-France, France";

export const delivery = (page: Page) =>
  page.getByRole("dialog", { name: "Today's delivery", exact: true });

export const skipButton = (page: Page) =>
  delivery(page).getByRole("button", { name: "Skip →", exact: true });

export async function queueDelivery(page: Page) {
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

export async function skipEntrance(page: Page) {
  await expect(page.locator('.greeting')).toContainText('Good ');
  if (await page.locator(".delivery-scene").count()) {
    await expect(delivery(page)).toBeVisible();
    try {
      await skipButton(page).click({ timeout: 3000 });
    } catch (error) {
      if (await delivery(page).isVisible()) throw error;
    }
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

export async function openWeather(page: Page) {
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

export async function expectTheme(page: Page, theme: string) {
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

export const PARIS = { version: 1 as const, label: CITY, latitude: 48.86, longitude: 2.35 };
export type WeatherPrefs = { location: typeof PARIS | null; unit: 'F' | 'C'; mode?: 'manual' | 'device' };

export async function mockWeatherPrefs(page: Page, initial: WeatherPrefs = { location: null, unit: 'F' }) {
  const state = { preferences: initial, saved: initial.location !== null || initial.unit !== 'F', writes: 0, etag: '"weather-mock-0"' };
  await page.route('**/api/weather/prefs', async (route) => {
    const headers = route.request().headers();
    if (route.request().method() === 'PUT') {
      const create = headers['if-none-match'] === '*';
      const replacing = headers['if-match'] === state.etag;
      if ((create && state.saved) || (!create && (!state.saved || !replacing))) {
        await route.fulfill({ status: 412, json: { code: 'precondition_failed' } });
        return;
      }
      state.preferences = route.request().postDataJSON() as WeatherPrefs;
      state.saved = true;
      state.writes++;
      state.etag = `"weather-mock-${state.writes}"`;
    }
    await route.fulfill({ json: { user_id: 'test-user', saved: state.saved, preferences: state.preferences }, headers: { etag: state.etag } });
  });
  return state;
}

export async function mockWeather(page: Page, initial?: WeatherPrefs) {
  const account = await mockWeatherPrefs(page, initial);
  const requests = { searches: 0, forecasts: 0, fail: false, account };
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

export async function selectCity(page: Page) {
  const panel = page.getByRole("region", { name: "Local weather" });
  await panel.getByLabel("City name").fill("Paris");
  await panel.getByRole("button", { name: "Search", exact: true }).click();
  await panel.getByRole("button", { name: CITY, exact: true }).click();
  await expect(panel.getByText("70°F", { exact: true })).toBeVisible();
}

export async function delayedForecast(page: Page) {
  const requests = await mockWeather(page);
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
    account: requests.account,
    pending,
    release: async () => {
      release();
      await delivered;
      // Let fetch/json and Svelte's DOM update consume the released response.
      await page.waitForTimeout(100);
    },
  };
}

export const backdropCases = [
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

export const iconPaths: Record<string, string[]> = {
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
