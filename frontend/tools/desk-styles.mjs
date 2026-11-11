/** Capture every computed style in the desk, so a CSS move can be proven neutral.
 *  Usage: node tools/desk-styles.mjs <out.json>
 */
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const API = 'http://localhost:4180';
const WEB = 'http://localhost:4173';
const P = '00000000-0000-4000-8000-000000000007';

const props = [
	'color', 'background-color', 'background-image',
	'border-top-width', 'border-top-style', 'border-top-color',
	'border-right-width', 'border-right-style', 'border-right-color',
	'border-bottom-width', 'border-bottom-style', 'border-bottom-color',
	'border-left-width', 'border-left-style', 'border-left-color',
	'border-top-left-radius', 'border-bottom-right-radius',
	'box-shadow', 'font-family', 'font-size', 'font-weight', 'font-style',
	'line-height', 'letter-spacing', 'text-transform', 'text-decoration-line',
	'display', 'position', 'width', 'height',
	'margin-top', 'margin-right', 'margin-bottom', 'margin-left',
	'padding-top', 'padding-right', 'padding-bottom', 'padding-left',
	'gap', 'grid-template-columns', 'grid-template-rows',
	'flex-direction', 'justify-content', 'align-items',
	'opacity', 'overflow-x', 'overflow-y', 'transform', 'z-index',
	'white-space', 'text-overflow', 'vertical-align', 'visibility', 'content', 'text-align'
];

const browser = await chromium.launch();
const shots = {};

for (const [name, viewport] of [
	['desktop', { width: 1440, height: 900 }],
	['narrow', { width: 390, height: 844 }]
]) {
	const context = await browser.newContext({ viewport, deviceScaleFactor: 1 });
	const page = await context.newPage();
	await page.request.post(`${API}/__layout-reset?profile=${P}`, { headers: { cookie: 'tdt_session=e2e' } });
	await context.addCookies([{ name: 'tdt_session', value: 'e2e', url: WEB }]);
	await page.goto(`${WEB}/papers/${P}/settings`, { waitUntil: 'networkidle' });
	await page.waitForTimeout(400);
	shots[name] = await page.evaluate((props) => {
		const root = document.querySelector('.settings-sheet');
		return [root, ...root.querySelectorAll('*')].map((el) => {
			const style = {};
			const computed = getComputedStyle(el);
			for (const prop of props) style[prop] = computed.getPropertyValue(prop);
			return { tag: el.tagName, cls: el.getAttribute('class') || '', style };
		});
	}, props);
	await context.close();
}

writeFileSync(process.argv[2], JSON.stringify(shots));
console.log(
	'captured',
	Object.entries(shots)
		.map(([name, list]) => `${name}:${list.length}`)
		.join(' ')
);
await browser.close();
