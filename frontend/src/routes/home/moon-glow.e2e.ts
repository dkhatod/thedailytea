import { expect, test } from "@playwright/test";
import {
  backdropCases,
  mockWeather,
  mockWeatherPrefs,
  PARIS,
} from "./homepage-support";

test.beforeEach(async ({ context, request, baseURL }, testInfo) => {
  const session = `moon-glow-${testInfo.testId}-${testInfo.repeatEachIndex}-${testInfo.retry}`;
  const response = await request.put(
    `http://localhost:${process.env.FAKE_API_PORT ?? 4180}/v1/me/appearance`,
    {
      headers: {
        cookie: `tdt_session=${session}`,
        "x-appearance-token": `appearance-${session}`,
      },
      data: { time_preference: "night" },
    },
  );
  expect(response.ok()).toBe(true);
  await context.addCookies([
    { name: "tdt_session", value: session, url: baseURL! },
  ]);
  await context.addInitScript(() => {
    const cached = JSON.stringify({ version: 1, value: "night" });
    localStorage.setItem("dailytea-appearance-last-v1", cached);
    localStorage.setItem("dailytea-appearance-v1:a", cached);
  });
});

test("moon stays inside the viewport", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.emulateMedia({ reducedMotion: "reduce" });

  await mockWeather(page);
  await page.goto("/home");
  const moon = page.locator(".backdrop .night-moon");
  await expect(moon).toBeVisible();
  const rect = await moon.boundingBox();
  expect(rect!.x).toBeGreaterThan(0);
  expect(rect!.x + rect!.width).toBeLessThanOrEqual(1280);
  expect(rect!.y).toBeGreaterThanOrEqual(0);
});

for (const theme of ["snow", "blizzard"]) {
  test(`${theme} snowbank stays visible at night with readable representative ink`, async ({
    page,
  }) => {
    const weather = backdropCases.find((item) => item.theme === theme)!;
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.emulateMedia({ reducedMotion: "reduce" });

    await mockWeatherPrefs(page, {
      location: PARIS,
      unit: "F",
      mode: "manual",
    });
    await page.route("https://api.open-meteo.com/**", (route) =>
      route.fulfill({
        json: {
          current: {
            time: Math.floor(Date.now() / 1000),
            temperature_2m: weather.temperature,
            weather_code: weather.code,
            wind_speed_10m: weather.wind,
          },
        },
      }),
    );
    await page.goto("/home");
    await expect(page.locator(".backdrop")).toHaveAttribute(
      "data-weather",
      theme,
    );
    await expect(page.locator("body")).toHaveAttribute("data-time", "night");
    const snow = page.locator(".backdrop .ground-snow");
    await expect(snow).toBeVisible();
    const ink = await page
      .locator(".mastbar nav a")
      .first()
      .evaluate((element) => getComputedStyle(element).color);
    const hideContent = await page.addStyleTag({
      content:
        ".mastbar, .app-content > :not(.backdrop) { visibility: hidden !important; }",
    });
    const withSnow = await page.screenshot({ animations: "disabled" });
    const hideSnow = await page.addStyleTag({
      content: ".ground-snow { visibility: hidden !important; }",
    });
    const withoutSnow = await page.screenshot({ animations: "disabled" });
    await hideSnow.evaluate((element) =>
      element.parentNode?.removeChild(element),
    );
    await hideContent.evaluate((element) =>
      element.parentNode?.removeChild(element),
    );
    const result = await page.evaluate(
      async ({ withSnow, withoutSnow, ink }) => {
        const canvas = document.createElement("canvas");
        canvas.width = 1280;
        canvas.height = 800;
        const ctx = canvas.getContext("2d")!;
        async function pixels(base64: string) {
          const image = new Image();
          image.src = `data:image/png;base64,${base64}`;
          await image.decode();
          ctx.drawImage(image, 0, 0);
          return ctx.getImageData(0, 0, 1280, 800).data;
        }
        const on = await pixels(withSnow),
          off = await pixels(withoutSnow);
        const lum = (rgb: number[]) =>
          rgb
            .map((v) => v / 255)
            .map((v) =>
              v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4,
            )
            .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
        const foreground = lum(ink.match(/\d+/g)!.slice(0, 3).map(Number));
        let changed = 0,
          minimum = Infinity,
          worst = "";
        for (let y = 680; y < 800; y += 2)
          for (let x = 0; x < 1280; x += 2) {
            const i = (y * 1280 + x) * 4;
            if (
              Math.max(off[i], off[i + 1], off[i + 2]) > 55 ||
              Math.max(
                ...[0, 1, 2].map((c) => Math.abs(on[i + c] - off[i + c])),
              ) < 5
            )
              continue;
            changed++;
            const background = lum([on[i], on[i + 1], on[i + 2]]);
            const ratio =
              (Math.max(foreground, background) + 0.05) /
              (Math.min(foreground, background) + 0.05);
            if (ratio < minimum) {
              minimum = ratio;
              worst = `${x},${y} ${on.slice(i, i + 3)} vs ${off.slice(i, i + 3)}`;
            }
          }
        return { changed, minimum, worst };
      },
      {
        withSnow: withSnow.toString("base64"),
        withoutSnow: withoutSnow.toString("base64"),
        ink,
      },
    );
    expect(result.changed).toBeGreaterThan(0);
    expect(result.minimum, JSON.stringify(result)).toBeGreaterThanOrEqual(4.5);
  });
}

for (const path of ["/home", "/archive", "/profile", "/sources"]) {
  for (const width of [375, 768, 1280, 1600]) {
    test(`night backdrop on ${path} at ${width}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 });
      await page.emulateMedia({ reducedMotion: "reduce" });

      await mockWeather(page);
      await page.goto(path);
      await expect(page.locator("body")).toHaveAttribute("data-time", "night");
      if (path === "/home")
        await expect(page.locator(".greeting")).toContainText("Good ");
      const backdrop = page.locator(".backdrop");
      const moon = backdrop.locator(".night-moon");
      await expect(backdrop).toHaveAttribute("aria-hidden", "true");
      await expect(backdrop).toHaveCSS("pointer-events", "none");
      await expect(backdrop.locator(".night-glow")).toBeVisible();
      for (const scroll of [0, 400]) {
        await page.evaluate(async (y) => {
          window.scrollTo(0, y);
          await new Promise<void>((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
          );
        }, scroll);
        // Sample the composited page with glyphs removed, then compare the actual
        // background under each affected text box with that text's rendered ink.
        const text = await page.evaluate(() => {
          const walker = document.createTreeWalker(
            document.body,
            NodeFilter.SHOW_TEXT,
          );
          const entries: {
            color: string;
            rects: { x: number; y: number; width: number; height: number }[];
            label: string;
          }[] = [];
          while (walker.nextNode()) {
            const node = walker.currentNode;
            const parent = node.parentElement;
            if (
              !node.textContent?.trim() ||
              !parent ||
              parent.closest(".backdrop")
            )
              continue;
            const style = getComputedStyle(parent);
            if (
              style.visibility !== "visible" ||
              style.display === "none" ||
              style.opacity !== "1"
            )
              continue;
            const range = document.createRange();
            range.selectNodeContents(node);
            const rects = Array.from(range.getClientRects())
              .filter(
                (r) =>
                  r.right > 0 &&
                  r.left < innerWidth &&
                  r.bottom > 0 &&
                  r.top < innerHeight,
              )
              .map((r) => ({
                x: r.x,
                y: r.y,
                width: r.width,
                height: r.height,
              }));
            if (rects.length)
              entries.push({
                color: style.color,
                rects,
                label: node.textContent.trim().slice(0, 60),
              });
          }
          return entries;
        });
        const hideInk = await page.addStyleTag({
          content:
            "* { -webkit-text-fill-color: transparent !important; text-shadow: none !important; }",
        });
        const image = await page.screenshot({ animations: "disabled" });
        const hideGlow = await page.addStyleTag({
          content:
            ".backdrop .night-glow, .backdrop .night-moon { visibility: hidden !important; }",
        });
        const baseline = await page.screenshot({ animations: "disabled" });
        await hideGlow.evaluate((element) =>
          element.parentNode?.removeChild(element),
        );
        await hideInk.evaluate((element) =>
          element.parentNode?.removeChild(element),
        );
        const failures = await page.evaluate(
          async ({ text, image, baseline }) => {
            const img = new Image();
            img.src = `data:image/png;base64,${image}`;
            await img.decode();
            const canvas = document.createElement("canvas");
            canvas.width = img.width;
            canvas.height = img.height;
            const ctx = canvas.getContext("2d")!;
            ctx.drawImage(img, 0, 0);
            const pixels = ctx.getImageData(
              0,
              0,
              canvas.width,
              canvas.height,
            ).data;
            const original = new Image();
            original.src = `data:image/png;base64,${baseline}`;
            await original.decode();
            ctx.drawImage(original, 0, 0);
            const withoutGlow = ctx.getImageData(
              0,
              0,
              canvas.width,
              canvas.height,
            ).data;
            const luminance = (rgb: number[]) =>
              rgb
                .map((v) => v / 255)
                .map((v) =>
                  v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4,
                )
                .reduce(
                  (sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i],
                  0,
                );
            const failed: string[] = [];
            for (const entry of text) {
              const rgb = entry.color.match(/[\d.]+/g)?.map(Number);
              if (!rgb || rgb.length < 3 || (rgb.length > 3 && rgb[3] !== 1))
                continue;
              const ink = luminance(rgb.slice(0, 3));
              let worst = Infinity;
              for (const r of entry.rects)
                for (
                  let y = Math.max(0, Math.floor(r.y));
                  y < Math.min(canvas.height, Math.ceil(r.y + r.height));
                  y += 2
                )
                  for (
                    let x = Math.max(0, Math.floor(r.x));
                    x < Math.min(canvas.width, Math.ceil(r.x + r.width));
                    x += 2
                  ) {
                    const i = (y * canvas.width + x) * 4;
                    if (
                      Math.max(
                        ...[0, 1, 2].map((c) =>
                          Math.abs(pixels[i + c] - withoutGlow[i + c]),
                        ),
                      ) < 2
                    )
                      continue;
                    const bg = luminance([
                      pixels[i],
                      pixels[i + 1],
                      pixels[i + 2],
                    ]);
                    worst = Math.min(
                      worst,
                      (Math.max(ink, bg) + 0.05) / (Math.min(ink, bg) + 0.05),
                    );
                  }
              if (worst < 4.5)
                failed.push(`${entry.label}: ${worst.toFixed(2)}`);
            }
            return failed;
          },
          {
            text,
            image: image.toString("base64"),
            baseline: baseline.toString("base64"),
          },
        );
        expect(failures).toEqual([]);
      }
      if (width >= 1280) await expect(moon).toBeVisible();
      await page.evaluate(() => {
        document.body.dataset.time = "day";
      });
      await expect(backdrop.locator(".night-sky")).toBeHidden();
    });
  }
}
