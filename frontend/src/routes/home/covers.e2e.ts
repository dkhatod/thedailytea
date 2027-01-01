import { PREVIEW_URL } from '../../../tests/ports';
import { expect, test } from '@playwright/test';
import { EDITION, LATEST, PAPER_ID, delivery, expectCoverStatus, returnFromReader, skipEntrance, viewKey } from './homepage-support';

test.beforeEach(async ({ context }) => {
  await context.addCookies([
    { name: "tdt_session", value: "e2e", url: PREVIEW_URL },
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
      name: "Read Popup test paper, edition 3",
      exact: true,
    }),
  ).toHaveAttribute("href", LATEST);
  await expect(
    page.getByRole("link", { name: /Settle in and read/ }),
  ).toHaveAttribute("href", LATEST);
  await list.click();
  await expect(list).toHaveAttribute("aria-pressed", "true");
  await expect(covers).toHaveAttribute("aria-pressed", "false");
  // The list holds the paper's newest edition; the covers view the same one.
  const row = page.getByRole("link", {
    name: /Popup test paper.*Edition No\. 3/,
  });
  await expect(row).toHaveAttribute("href", LATEST);
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 2",
      exact: true,
    }),
  ).toHaveCount(0);
  await covers.click();
  await expect(
    page.getByRole("link", {
      name: "Read Popup test paper, edition 3",
      exact: true,
    }),
  ).toBeVisible();
  await list.click();
  await row.click();
  await expect(page).toHaveURL(LATEST);
  await expect(
    page.getByText("At the top of the tide").first(),
  ).toBeVisible();
});

test("greeting follows the reader local day while summary keeps the paper observation", async ({ browser }) => {
  const context = await browser.newContext({ timezoneId: "America/Los_Angeles", baseURL: PREVIEW_URL });
    await context.addCookies([{ name: "tdt_session", value: "e2e", url: PREVIEW_URL }]);
  const page = await context.newPage();
  try {
    await page.clock.install({ time: new Date("2026-10-13T06:59:30Z") });
    await page.goto("/home");
    await skipEntrance(page);
    await expect(page.locator("h1#papers")).toHaveText("Good night, reader");
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 2 new, 0 quiet");
    await page.clock.runFor(60_000);
    await expect(page.locator("h1#papers")).toHaveText("Good night, reader");
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 2 new, 0 quiet");
    await page.clock.setSystemTime(new Date("2026-10-14T12:00:00Z"));
    await page.clock.runFor(60_000);
    await expect(page.locator("h1#papers")).toHaveText("Good morning, reader");
    await expect(page.locator(".section-head")).toHaveText("Today’s editions · 2 new, 0 quiet");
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
      response.url().includes(`${LATEST}/__data.json`) && response.ok(),
  );
  await page
    .getByRole("link", {
      name: "Read Popup test paper, edition 3",
      exact: true,
    })
    .hover();
  await prefetched;
  await expect(page).toHaveURL("/home");
  expect(
    await page.evaluate((key) => localStorage.getItem(key), viewKey(3)),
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
    await page.evaluate((key) => localStorage.getItem(key), viewKey(3)),
  ).toBeNull();
});

test("actually opening latest edition marks Read without finishing and persists through home and reload", async ({
  page,
}) => {
  await page.goto("/home");
  await expectCoverStatus(page, "New today");
  await page
    .getByRole("link", {
      name: "Read Popup test paper, edition 3",
      exact: true,
    })
    .click();
  await expect(page).toHaveURL(LATEST);
  await expect(
    page.getByText("At the top of the tide").first(),
  ).toBeVisible();
  await expect
    .poll(() => page.evaluate((key) => localStorage.getItem(key), viewKey(3)))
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
  await expect(page).toHaveURL(LATEST);
  await expect(
    page.getByText("At the top of the tide").first(),
  ).toBeVisible();
  await returnFromReader(page);
  await expectCoverStatus(page, "Status unavailable");
  expect(errors).toEqual([]);
});

test("malformed edition marker reports Status unavailable rather than Read", async ({
  page,
}) => {
  // The marker the homepage reads is the latest edition's (No. 3).
  await page.addInitScript(
    (key) => localStorage.setItem(key, "not-a-view-marker"),
    viewKey(3),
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
    // The tab opens the latest edition; the homepage reflects the latest's marker.
    await reader.goto(LATEST);
    await expect(
      reader.getByText("At the top of the tide").first(),
    ).toBeVisible();
    await expect
      .poll(() =>
        reader.evaluate((key) => localStorage.getItem(key), viewKey(3)),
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
  expect(await brand.evaluate((element) => getComputedStyle(element).fontFamily)).toContain("TDT Playfair");
  const nav = page.getByRole("navigation", { name: "Primary", exact: true });
  await expect(nav.getByRole("link")).toHaveText(["Home", "My Sources", "Archive", "Extensions", "Profile"]);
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
  await expect(nav.getByRole("link", { name: "Paper settings", exact: true })).toHaveCount(0);
  await nav.getByRole("link", { name: "My Sources", exact: true }).click();
  await expect(page).toHaveURL(`/papers/${PAPER_ID}/sources`);
  await expect(page.locator('details.weather-settings')).toBeVisible();
  await expect(page.getByRole("banner").getByRole("link", { name: "The Daily Tea" })).toBeVisible();
  await expect(
    page.getByText("Settings test source", { exact: true }).first(),
  ).toBeVisible();
});
