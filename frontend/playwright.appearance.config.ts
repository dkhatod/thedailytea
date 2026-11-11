import { defineConfig } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import base from './playwright.config';

// Allocate separate ports so this focused suite never reuses a developer's API
// or preview server. The variables are inherited by Playwright workers.
if (!process.env.TDT_APPEARANCE_API_PORT || !process.env.TDT_APPEARANCE_WEB_PORT) {
	const ports = JSON.parse(execFileSync(process.execPath, ['-e', `
		const net = require('node:net');
		const a = net.createServer();
		const b = net.createServer();
		a.listen(0, '127.0.0.1', () => b.listen(0, '127.0.0.1', () => {
			console.log(JSON.stringify([a.address().port, b.address().port]));
			a.close(); b.close();
		}));
	`], { encoding: 'utf8' })) as [number, number];
	process.env.TDT_APPEARANCE_API_PORT = String(ports[0]);
	process.env.TDT_APPEARANCE_WEB_PORT = String(ports[1]);
}
const apiPort = process.env.TDT_APPEARANCE_API_PORT;
const webPort = process.env.TDT_APPEARANCE_WEB_PORT;
process.env.FAKE_API_PORT = apiPort;

export default defineConfig({
	...base,
	webServer: [
		{ command: 'node tests/fake-api.mjs', url: `http://localhost:${apiPort}/healthz`, env: { FAKE_API_PORT: apiPort }, reuseExistingServer: false },
		{
			command: `npm run build && npm run preview -- --port ${webPort} --strictPort`,
			port: Number(webPort),
			env: { INTERNAL_API_URL: `http://localhost:${apiPort}`, SAMPLE_EDITIONS: '1' },
			reuseExistingServer: false
		}
	],
	use: { ...base.use, baseURL: `http://localhost:${webPort}` }
});
