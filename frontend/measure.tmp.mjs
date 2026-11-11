import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.waitForTimeout(600);
const out = await page.evaluate(() => {
	const rows = [];
	for (const s of document.querySelectorAll('.folio-group > summary')) {
		const h3 = s.querySelector('h3'), svg = s.querySelector('.folio-chevron');
		if (!h3 || !svg) continue;
		const a = h3.getBoundingClientRect(), b = svg.getBoundingClientRect();
		const range = document.createRange(); range.selectNodeContents(h3.firstChild ?? h3);
		const t = range.getBoundingClientRect();
		rows.push({ text: h3.textContent.trim(), h3Box: [+a.top.toFixed(1), +a.height.toFixed(1)], ink: [+t.top.toFixed(1), +t.height.toFixed(1)], svg: [+b.top.toFixed(1), +b.height.toFixed(1)], svgVsInkCenter: +((b.top + b.height/2) - (t.top + t.height/2)).toFixed(2), svgRight: +b.right.toFixed(1), h3Right: +a.right.toFixed(1) });
	}
	return rows;
});
console.log(JSON.stringify(out, null, 1));
const railText = await page.evaluate(() => Array.from(document.querySelectorAll('.rail-eyebrow, .outcome, .panel-head, .folio-heading, .folio-intro, .folio-eyebrow')).map(n => `${n.className.split(' ')[0]}: ${n.textContent.replace(/\s+/g,' ').trim().slice(0,90)}`));
console.log(railText.join('\n'));
await browser.close();
