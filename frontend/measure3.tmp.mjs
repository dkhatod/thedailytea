import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.waitForTimeout(600);
const rows = await page.evaluate(() => {
	const out = [];
	const folio = document.querySelector('.folio:not([hidden])');
	for (const s of folio.querySelectorAll('.folio-group > summary')) {
		const h3 = s.querySelector('h3'), svg = s.querySelector('.folio-chevron');
		const a = h3.getBoundingClientRect(), b = svg.getBoundingClientRect();
		const range = document.createRange(); range.selectNodeContents(h3);
		const t = range.getBoundingClientRect();
		out.push([h3.textContent.trim().slice(0, 22), 'h3box ' + a.top.toFixed(1) + '/' + a.height.toFixed(1), 'ink ' + t.top.toFixed(1) + '/' + t.height.toFixed(1), 'svg ' + b.top.toFixed(1) + '/' + b.height.toFixed(1), 'iconCenterVsInkCenter ' + ((b.top + b.height / 2) - (t.top + t.height / 2)).toFixed(2), 'iconRight ' + b.right.toFixed(1) + ' sumRight ' + s.getBoundingClientRect().right.toFixed(1)]);
	}
	return out;
});
for (const r of rows) console.log(r.join(' | '));
await browser.close();
