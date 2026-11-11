import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.waitForTimeout(600);
console.log(await page.evaluate(() => {
	const out = [];
	document.querySelectorAll('.folio').forEach((f, i) => {
		const r = f.getBoundingClientRect();
		const g = [...f.querySelectorAll('.folio-group')];
		out.push(`folio${i} hidden=${f.hasAttribute('hidden')} box=${Math.round(r.width)}x${Math.round(r.height)} groups=${g.length} firstGroupH=${g[0] ? Math.round(g[0].getBoundingClientRect().height) : '-'} display=${g[0] ? getComputedStyle(g[0]).display : '-'}`);
	});
	return out.join('\n');
}));
await browser.close();
