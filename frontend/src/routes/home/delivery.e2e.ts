import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { CITY, EDITION, LATEST, LOCATION_KEY, backdropCases, delivery, expectTheme, openWeather, queueDelivery, returnFromReader, skipButton, skipEntrance } from './homepage-support';

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    { name: "tdt_session", value: "e2e", url: PREVIEW_URL },
  ]);
});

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
        name: "Read Popup test paper, edition 3",
        exact: true,
      }),
    ).toHaveAttribute("href", LATEST);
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

/**
 * Advance the fake clock in fixed steps until `done()` holds, and report how many
 * milliseconds of page time that took. Fake time is exact, so the only slack is
 * the sampling step: the boundary lies in the last step's window.
 */
async function advanceUntil(
  page: import("@playwright/test").Page,
  done: () => Promise<boolean>,
  step = 16,
  limit = 12000,
): Promise<number> {
  let elapsed = 0;
  while (elapsed < limit) {
    if (await done()) return elapsed;
    await page.clock.runFor(step);
    elapsed += step;
  }
  throw new Error(`the page never reached the state after ${elapsed} ms`);
}

test("delivery naturally unfolds at 4.7 seconds then fades for 0.7 seconds", async ({
  page,
}) => {
  // Time here belongs to the page, not the wall: the clock is installed before
  // the first byte and only these steps move it. Sampling a running clock made
  // the test race page load, and a loaded machine is what flaked.
  await page.clock.install({ time: new Date("2026-11-01T09:00:00Z") });
  await page.clock.pauseAt(new Date("2026-11-01T09:00:00Z"));
  await queueDelivery(page);
  await page.goto("/home");

  const scene = page.locator(".delivery-scene");
  // The entrance starts when the scene begins playing; that is the instant the
  // 4.7 s timer is scheduled from.
  await advanceUntil(page, () =>
    scene.evaluate((element) => element.classList.contains("play")),
  );
  await expect(delivery(page)).toBeVisible();
  const entered = await page.evaluate(() => Date.now());

  // The entrance ends 4.7 s later, inside one sampling step of it.
  const untilDone = await advanceUntil(page, () =>
    scene.evaluate((element) => element.classList.contains("done")),
  );
  expect(Math.abs(untilDone - 4700)).toBeLessThanOrEqual(32);
  // The scene was painted through the whole entrance, and the page was inert.
  expect(await page.evaluate(() => Date.now()) - entered).toBeGreaterThan(4000);
  await expect(page.locator(".homepage-content")).toHaveAttribute("inert", "");
  await expect(page.locator(".mastbar")).toHaveAttribute("inert", "");

  // The fade is 0.7 s of transition on both layers, and the page stays inert for
  // all of it, then the paper is released.
  await expect(scene).toHaveCSS("transition-duration", "0.7s, 0.7s");
  const untilReleased = await advanceUntil(page, async () =>
    (await page.locator(".homepage-content").getAttribute("inert")) === null,
  );
  expect(Math.abs(untilReleased - 700)).toBeLessThanOrEqual(32);
  await expect(delivery(page)).toBeHidden();
  await expect(page.locator(".mastbar")).not.toHaveAttribute("inert", "");
  await expect(page.locator(".mastbar .brand")).toBeVisible();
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
  await page.getByRole('link', { name: 'Read Popup test paper, edition 3', exact: true }).click();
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
      name: "Read Popup test paper, edition 3",
      exact: true,
    });
    await expect(cover).toBeVisible();
    await expect(cover).toHaveAttribute("href", LATEST);
    await expect(page.locator("details.weather-settings")).not.toHaveAttribute(
      "open",
      "",
    );
    await cover.click();
    await expect(page).toHaveURL(LATEST);
    await page.goto("/home");
    await page
      .getByRole("navigation", { name: "Primary" })
      .getByRole("link", { name: "My Sources", exact: true })
      .click();
    await expect(page).toHaveURL("/sources");
  });
});
