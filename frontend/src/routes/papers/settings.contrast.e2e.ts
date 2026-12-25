import { expect, test } from '@playwright/test';
import { FAKE_API, PREVIEW_URL } from '../../../tests/ports';

const PROFILE = '00000000-0000-4000-8000-00000000000b';

test('settings stay readable in both day and night appearances', async ({ page, context, request }, testInfo) => {
  const reset = await request.post(`${FAKE_API}/__layout-reset?profile=${PROFILE}`, { headers: { cookie: 'tdt_session=e2e' } });
  expect(reset.ok()).toBeTruthy();
  await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: PREVIEW_URL }]);
  await page.goto(`/papers/${PROFILE}/settings?view=paper`);
  await page.waitForLoadState('networkidle');
  const backgrounds: string[] = [];
  for (const time of ['day', 'night']) {
    await page.evaluate((value) => { document.body.dataset.time = value; }, time);
    await expect(page.locator('body')).toHaveAttribute('data-time', time);
    await page.waitForTimeout(220);
    backgrounds.push(await page.locator('.ps-sheet').first().evaluate((element) => getComputedStyle(element).backgroundColor));
    const contrasts = await page.evaluate(() => {
      const color = (value: string) => (value.match(/[\d.]+/g) ?? []).slice(0, 3).map(Number);
      const luminance = (rgb: number[]) => rgb.map((n) => { const s = n / 255; return s <= .04045 ? s / 12.92 : ((s + .055) / 1.055) ** 2.4; }).reduce((sum, n, i) => sum + n * [0.2126, 0.7152, 0.0722][i], 0);
      const ratio = (a: number[], b: number[]) => { const x = luminance(a); const y = luminance(b); return (Math.max(x,y)+.05)/(Math.min(x,y)+.05); };
      return [
        ['.ps-sheet h2', '.ps-sheet'],
        ['.ps-cab-nav a[aria-current="page"]', '.ps-cab-nav a[aria-current="page"]'],
        ['.ps-cab-nav a:not([aria-current])', '.ps-cabinet'],
        ['.ps-seg button[aria-pressed="true"]', '.ps-seg button[aria-pressed="true"]'],
        ['.ps-topbar .ps-btn-primary', '.ps-topbar .ps-btn-primary']
      ].map(([text, surface]) => {
        const foreground = document.querySelector(text); const background = document.querySelector(surface);
        if (!foreground || !background) throw new Error(`Missing ${text} or ${surface}`);
        return { text, value: ratio(color(getComputedStyle(foreground).color), color(getComputedStyle(background).backgroundColor)) };
      });
    });
    const screenshot = await page.screenshot();
    await testInfo.attach(`settings-${time}`, { body: screenshot, contentType: 'image/png' });
    if (process.env.SETTINGS_SCREENSHOTS) {
      await page.screenshot({ path: `${process.env.SETTINGS_SCREENSHOTS}/settings-${time}.png` });
    }
    for (const result of contrasts) expect(result.value, `${time}: ${result.text}`).toBeGreaterThanOrEqual(4.5);
  }
  expect(backgrounds[0], 'day and night must actually use different surfaces').not.toBe(backgrounds[1]);
});
