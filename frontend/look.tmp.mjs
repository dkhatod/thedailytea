import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 1 });
await page.context().addCookies([{ name: 'tdt_session', value: 'e2e', url: 'http://localhost:4173' }]);
await page.goto('http://localhost:4173/papers/00000000-0000-4000-8000-000000000001/settings', { waitUntil: 'networkidle' });
await page.waitForTimeout(700);
await page.screenshot({ path: '/tmp/desk2.png' });
console.log(await page.evaluate(() => {
	const bar = document.querySelector('.workbar');
	const tools = document.querySelector('.workbar-tools');
	const rail = document.querySelector('.rail-title');
	const groups = [...document.querySelectorAll('.folio:not([hidden]) details.folio-group > summary h3')].map(h => h.textContent.trim());
	const groupsEmpty = [...document.querySelectorAll('.folio-empty details.folio-group > summary h3')].map(h => h.textContent.trim());
	return JSON.stringify({ barH: Math.round(bar.getBoundingClientRect().height), tools: tools?.innerText.replace(/\n/g, ' | '), rail: rail?.innerText, groups, groupsEmpty }, null, 1);
}));
await page.locator('.workbar').screenshot({ path: '/tmp/bar.png' });
await page.locator('.folio:not([hidden])').screenshot({ path: '/tmp/rail2.png' });
await browser.close();
