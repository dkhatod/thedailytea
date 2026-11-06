import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.getByTestId('settings-form').waitFor();
// open a section so the folio shows
const first = page.locator('[data-testid=layout-form] li button, [data-testid=layout-form] li [data-testid=block-toggle]').first();
await first.click().catch(() => {});
await page.waitForTimeout(600);
const boxes = await page.evaluate(() => {
	const out = [];
	for (const summary of document.querySelectorAll('.folio-group > summary')) {
		const h3 = summary.querySelector('h3');
		const svg = summary.querySelector('.folio-chevron');
		if (!h3 || !svg) continue;
		const a = h3.getBoundingClientRect(), b = svg.getBoundingClientRect();
		const cs = getComputedStyle(h3);
		out.push({
			text: h3.textContent.trim(),
			h3: { top: +a.top.toFixed(1), bottom: +a.bottom.toFixed(1), height: +a.height.toFixed(1) },
			svg: { top: +b.top.toFixed(1), bottom: +b.bottom.toFixed(1), height: +b.height.toFixed(1) },
			svgCenterVsTextCenter: +((b.top + b.height / 2) - (a.top + a.height / 2)).toFixed(1),
			lineHeight: cs.lineHeight, fontSize: cs.fontSize
		});
	}
	return out;
});
console.log(JSON.stringify(boxes, null, 1));
const folio = page.locator('.folio:not([hidden])').first();
await folio.screenshot({ path: '/tmp/folio-chevron.png' });
await browser.close();
