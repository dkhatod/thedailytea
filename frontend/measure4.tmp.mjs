import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.waitForTimeout(600);
console.log(await page.evaluate(() => {
	const s = document.querySelector('.folio:not([hidden]) .folio-group > summary');
	const h3 = s.querySelector('h3'), svg = s.querySelector('.folio-chevron');
	const pick = (el, props) => props.map((p) => `${p}=${getComputedStyle(el)[p]}`).join(' ');
	return [
		'summary  ' + pick(s, ['display', 'alignItems', 'justifyContent', 'lineHeight', 'fontSize', 'padding', 'minHeight']),
		'h3       ' + pick(h3, ['display', 'margin', 'lineHeight', 'fontSize', 'alignSelf', 'height', 'fontFamily']),
		'svg      ' + pick(svg, ['display', 'width', 'height', 'alignSelf', 'verticalAlign', 'margin', 'transform'])
	].join('\n');
}));
await browser.close();
