import { defineConfig } from '@playwright/test';
import base from './playwright.config';

export default defineConfig({
	...base,
	webServer: [
		{ command: 'node tests/fake-api.mjs', url: 'http://localhost:4187/healthz', env: { FAKE_API_PORT: '4187' } },
		{ command: 'npm run dev -- --port 4175 --strictPort', port: 4175, env: { INTERNAL_API_URL: 'http://localhost:4187', SAMPLE_EDITIONS: '1' } }
	],
	use: { ...base.use, baseURL: 'http://localhost:4175' }
});
