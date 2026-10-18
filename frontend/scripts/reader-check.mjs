/**
 * Browser check for the reader, kept because three ad-hoc scripts failed on
 * their own assumptions rather than on the product.
 *
 * Rules, learned the hard way: one fixed port, assert the reader mounted before
 * asserting anything about it, read the DOM before clicking it, and sample the
 * camera while a turn is in flight — a transition that never runs looks
 * identical to one that finished.
 */
import { chromium } from 'playwright';

const PORT = process.env.READER_PORT ?? 5173;
const URL_ = process.env.READER_URL ?? `http://localhost:${PORT}/papers/placed/editions/45`;
const problems = [];
const say = (...a) => console.log(...a);

const browser = await chromium.launch();
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
await context.addCookies([{ name: 'tdt_session', value: 'x', url: `http://localhost:${PORT}` }]);
const page = await context.newPage();
page.on('pageerror', (e) => problems.push(`pageerror: ${e}`));
page.on('console', (m) => m.type() === 'error' && problems.push(`console: ${m.text()}`));

try {
	await page.goto(URL_, { waitUntil: 'domcontentloaded' });
	await page.waitForSelector('.reader', { timeout: 15000 });
	await page.waitForTimeout(700);

	const state = await page.evaluate(() => ({
		url: location.pathname,
		sheets: document.querySelectorAll('[id^="page-"]').length,
		world: document.querySelector('.reader [style*="translate3d"]') !== null,
		toolbar: [...document.querySelectorAll('.reader-toolbar button, .reader-toolbar a')]
			.map((b) => (b.textContent ?? '').trim().replace(/\s+/g, ' '))
			.filter(Boolean)
	}));
	say('mounted:', JSON.stringify({ url: state.url, sheets: state.sheets, world: state.world }));
	say('toolbar:', JSON.stringify(state.toolbar));
	if (state.sheets === 0) throw new Error('the reader mounted with no sheets');
	if (!state.world) throw new Error('the camera world is missing');

	const read = () =>
		page.evaluate(() => {
			const el = document.querySelector('.reader [style*="translate3d"]');
			if (!el) return null;
			const cs = getComputedStyle(el);
			return { t: cs.transform.slice(0, 40), prop: cs.transitionProperty, dur: cs.transitionDuration };
		});

	say('before:', JSON.stringify(await read()));
	const tab = state.toolbar.find((label) => /^[A-Z]\d+$/.test(label) && !/@shelf/.test(label));
	say('turning to:', tab ?? '(no page tab found)');
	if (tab) {
		await page.evaluate((label) => {
			const button = [...document.querySelectorAll('.reader-toolbar button')].find(
				(b) => (b.textContent ?? '').trim() === label
			);
			button?.click();
		}, tab);
		const frames = [];
		let waited = 0;
		for (const step of [30, 80, 150, 600]) {
			await page.waitForTimeout(step - waited);
			waited = step;
			frames.push({ at: `${step}ms`, ...(await read()) });
		}
		for (const f of frames) say(` ${f.at} prop=${f.prop} dur=${f.dur} ${f.t}`);
		const distinct = new Set(frames.map((f) => f.t)).size;
		say(distinct > 1 ? 'motion: the camera moves through intermediate frames' : 'motion: no intermediate frames seen');
	}
} finally {
	say('errors:', problems.length ? problems.slice(0, 3) : 'none');
	await browser.close();
}
