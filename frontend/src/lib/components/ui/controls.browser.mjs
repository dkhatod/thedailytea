// Isolated browser behavior probe. No app build, routes, or shared Playwright config.
import { createServer } from 'vite';
import { svelte, vitePreprocess } from '@sveltejs/vite-plugin-svelte';
import { chromium } from '@playwright/test';
import assert from 'node:assert/strict';
const server = await createServer({
 configFile: false,
 cacheDir: 'node_modules/.vite-paper-controls',
 optimizeDeps: { include: ['svelte', 'bits-ui'] },
 plugins: [svelte({ preprocess: vitePreprocess() }), {
  name: 'paper-controls-fixture',
  resolveId(id) { if (id === 'virtual:paper-controls-entry') return id; },
  load(id) { if (id === 'virtual:paper-controls-entry') return 'import { mount } from "svelte"; import Fixture from "/src/lib/components/ui/ControlsFixture.svelte"; mount(Fixture, { target: document.querySelector("#app") });'; },
  configureServer(server) {
   server.middlewares.use('/paper-controls-fixture', (_req, res) => {
    res.setHeader('Content-Type', 'text/html');
    res.end('<!doctype html><html><body><div id="app"></div><script type="module" src="/@id/virtual:paper-controls-entry"></script></body></html>');
   });
  }
 }],
 server: { port: 0, host: '127.0.0.1' }
});
let browser;
try {
 await server.listen();
 browser = await chromium.launch({ headless: true });
 const page = await browser.newPage();
 /** @type {string[]} */
 const errors = [];
 page.on('pageerror', error => errors.push(error.message));
 const address = server.httpServer?.address();
 assert.ok(address && typeof address !== 'string');
 await page.goto(`http://127.0.0.1:${address.port}/paper-controls-fixture`);
 const checkbox = page.getByRole('checkbox', { name: 'Images' });
 await checkbox.waitFor();
 await page.waitForFunction(() => document.querySelector('[data-checkbox-root]'));
 assert.equal(await checkbox.count(), 1);
 await page.getByText('Images', { exact: true }).click();
 await page.waitForFunction(() => document.querySelector('#checked')?.textContent === 'false');
 assert.equal(await page.locator('#callback').textContent(), 'false');
 await checkbox.press('Space');
 await page.waitForFunction(() => document.querySelector('#checked')?.textContent === 'true');
 assert.deepEqual(await page.evaluate(() => { const form = document.querySelector('form'); if (!form) throw new Error('Missing form'); return new FormData(form).getAll('images'); }), ['on']);
 await page.getByRole('radio', { name: 'Compact', exact: true }).focus();
 await page.keyboard.press('ArrowDown');
 await page.waitForFunction(() => document.querySelector('#selection')?.textContent === 'roomy');
 assert.deepEqual(await page.evaluate(() => { const form = document.querySelector('form'); if (!form) throw new Error('Missing form'); return new FormData(form).getAll('density'); }), ['roomy']);
 await page.getByLabel('Count', { exact: true }).fill('12');
 assert.equal(await page.locator('#number').textContent(), 'number:12');
 await page.getByLabel('Count', { exact: true }).fill('');
 assert.equal(await page.locator('#number').textContent(), 'object:null');
 assert.deepEqual(errors, []);
 const { render } = await server.ssrLoadModule('svelte/server');
 const { default: Fixture } = await server.ssrLoadModule('/src/lib/components/ui/ControlsFixture.svelte');
 const nativePage = await browser.newPage({ javaScriptEnabled: false });
 await nativePage.setContent(render(Fixture).body);
 await nativePage.getByLabel('Images', { exact: true }).uncheck();
 await nativePage.getByLabel('Roomy', { exact: true }).check();
 assert.equal(await nativePage.getByLabel('Images', { exact: true }).isChecked(), false);
 assert.equal(await nativePage.getByLabel('Roomy', { exact: true }).isChecked(), true);
 console.log('PASS Chromium no-JS: native SSR checkbox and grouped radio interactions');
 console.log('PASS Chromium: Bits checkbox labels/Space/binding/callbacks, radio arrows/binding, unique FormData values, number coercion/empty value');
} finally { await browser?.close(); await server.close(); }
