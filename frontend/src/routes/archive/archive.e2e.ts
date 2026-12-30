import { PREVIEW_URL } from '../../../tests/ports';
import { chromium, webkit, expect, test } from "@playwright/test";
import { createServer } from "node:http";
import { spawn, type ChildProcess } from "node:child_process";
import type { AddressInfo } from "node:net";

const profile = "00000000-0000-4000-8000-000000000001";

for (const browserName of ["chromium", "webkit"] as const) {
	test.describe(`content-sized archive shelf in ${browserName}`, () => {
		test.use({ javaScriptEnabled: false });
		const api = createServer((req, res) => {
			res.setHeader("content-type", "application/json");
			const url = new URL(req.url ?? "/", "http://localhost");
			res.end(
				JSON.stringify(
					url.pathname === "/v1/papers/default"
						? { id: profile, name: "Archive fixture paper" }
						: {
								items: (url.searchParams.has("cursor")
									? [1]
									: [0, 5, 10, 20]
								).map((item_count, i) => ({
									id: `fixture-${i}`,
									number: i + 1,
									composed_at: "2026-10-26T12:00:00Z",
									item_count,
								})),
								next_cursor: url.searchParams.has("cursor") ? null : "older",
							},
				),
			);
		});
		let app: ChildProcess;
		const origin = "http://localhost:4193";
		test.beforeAll(async () => {
			await new Promise<void>((resolve) => api.listen(0, "127.0.0.1", resolve));
			app = spawn(process.execPath, ["build/index.js"], {
				env: {
					...process.env,
					PORT: "4193",
					HOST: "127.0.0.1",
					ORIGIN: origin,
					INTERNAL_API_URL: `http://127.0.0.1:${(api.address() as AddressInfo).port}`,
				},
				stdio: "ignore",
			});
			await expect
				.poll(async () => {
					try {
						return (await fetch(`${origin}/archive`, { redirect: "manual" }))
							.status;
					} catch {
						return 0;
					}
				})
				.toBe(303);
		});
		test.afterAll(async () => {
			app?.kill();
			await new Promise<void>((resolve) => api.close(() => resolve()));
		});
		for (const width of [1280, 375]) {
			test(`one aligned shelf, contained scrolling and keyboard access at ${width}px`, async ({}, testInfo) => {
				const browser = await { chromium, webkit }[browserName].launch();
				const context = await browser.newContext({ javaScriptEnabled: false });
				const page = await context.newPage();
				try {
					await page.setViewportSize({ width, height: 900 });
					await context.addCookies([
						{ name: "tdt_session", value: "archive-geometry", url: origin },
					]);
					await page.goto(`${origin}/archive`);
					await page.evaluate(() => document.fonts.ready);
					await expect(page.locator(".rail")).toHaveCount(1);
					await expect(page.locator(".shelf")).toHaveCount(1);
					const measurements = await page
						.locator(".cover")
						.evaluateAll((covers) =>
							covers.map((cover) => {
								const element = cover as HTMLElement;
								return {
									height: element.offsetHeight,
									width: element.offsetWidth,
									bottom: element.offsetTop + element.offsetHeight,
									visualBottom: element.getBoundingClientRect().bottom,
									contentFits: element.scrollHeight <= element.clientHeight,
								};
							}),
						);
					expect(measurements.map((cover) => cover.height)).toEqual([
						360, 390, 420, 450,
					]);
					expect(measurements.map((cover) => cover.width)).toEqual([
						240, 252, 264, 276,
					]);
					expect(new Set(measurements.map((cover) => cover.bottom)).size).toBe(
						1,
					);
					expect(
						Math.max(...measurements.map((cover) => cover.visualBottom)) -
							Math.min(...measurements.map((cover) => cover.visualBottom)),
					).toBeLessThan(2);
					expect(measurements.every((cover) => cover.contentFits)).toBe(true);
					expect(
						await page.evaluate(
							() => document.documentElement.scrollWidth <= innerWidth,
						),
					).toBe(true);
					if (width === 375) {
						expect(
							await page
								.locator(".shelf")
								.evaluate((shelf) => shelf.scrollWidth > shelf.clientWidth),
						).toBe(true);
						await page.getByRole("link", { name: "List", exact: true }).focus();
						for (let i = 0; i < 4; i++) {
							await page.keyboard.press(
								browserName === "webkit" ? "Alt+Tab" : "Tab",
							);
							await expect(page.locator(".cover").nth(i)).toBeFocused();
						}
						await expect
							.poll(() =>
								page.locator(".shelf").evaluate((shelf) => shelf.scrollLeft),
							)
							.toBeGreaterThan(0);
						for (let i = 0; i < 20; i++)
							await page.keyboard.press("ArrowRight");
						await expect
							.poll(async () => {
								const last = await page.locator(".cover").last().boundingBox();
								return last!.x >= 0 && last!.x + last!.width <= width;
							})
							.toBe(true);
					}
					await testInfo.attach("shelf-measurements", {
						body: JSON.stringify(
							{ browserName, viewport: width, measurements },
							null,
							2,
						),
						contentType: "application/json",
					});
					console.log(
						JSON.stringify({ browserName, viewport: width, measurements }),
					);
					await page.getByRole("link", { name: "List", exact: true }).click();
					await expect(page.locator(".row")).toHaveCount(4);
					await expect(page.locator(".rail")).toHaveCount(0);
					await page.getByRole("link", { name: "Older →" }).click();
					await expect(page).toHaveURL(/view=list&cursor=older$/);
					await expect(page.locator(".row")).toHaveCount(1);
					await expect(page.getByRole("link", { name: "Older →" })).toHaveCount(
						0,
					);
					await page.getByRole("link", { name: "← Newest" }).click();
					await expect(page.locator(".row")).toHaveCount(4);
				} finally {
					await browser.close();
				}
			});
		}
	});
}
test.describe("archive without JavaScript", () => {
	test.use({ javaScriptEnabled: false });
	test("requires sign-in", async ({ page }) => {
		await page.goto("/archive");
		await expect(page).toHaveURL(/\/login$/);
	});
	test("native view and cursor links preserve finite navigation @smoke", async ({
		page,
		context,
	}) => {
		await context.addCookies([
			{
				name: "tdt_session",
				value: "archive-test",
				url: PREVIEW_URL,
			},
		]);
		const response = await page.goto("/archive");
		expect(response?.headers()["cache-control"]).toContain("no-store");
		const primary = page.getByRole("navigation", {
			name: "Primary",
			exact: true,
		});
		await expect(primary.getByRole("link")).toHaveText([
			"Home",
			"My Sources",
			"Archive",
			"Extensions",
			"Profile",
		]);
		await expect(
			page.getByRole("link", { name: "Read Popup test paper, edition 2" }),
		).toHaveAttribute("href", `/papers/${profile}/editions/2`);
		await page
			.getByRole("navigation", { name: "Archive view" })
			.getByRole("link", { name: "List", exact: true })
			.click();
		await expect(page).toHaveURL(/view=list$/);
		await page.getByRole("link", { name: "Older →" }).click();
		await expect(page).toHaveURL(/view=list&cursor=page2$/);
		await expect(
			page.getByRole("heading", {
				name: "Popup test paper · No. 1",
				exact: true,
			}),
		).toBeVisible();
		await expect(page.getByRole("link", { name: "Older →" })).toHaveCount(0);
		await page
			.getByRole("navigation", { name: "Archive view" })
			.getByRole("link", { name: "Dashboard" })
			.click();
		await expect(page).toHaveURL(/view=dashboard&cursor=page2$/);
		await expect(
			page.getByRole("link", { name: "Read Popup test paper, edition 1" }),
		).toBeVisible();
		await page.getByRole("link", { name: "← Newest" }).click();
		await expect(page).toHaveURL(/view=dashboard$/);
		await expect(
			page.getByRole("link", { name: "Read Popup test paper, edition 2" }),
		).toBeVisible();
	});
});
