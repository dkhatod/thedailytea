import { defineConfig } from '@playwright/test';

export default defineConfig({
	testDir: './tests/studies',
	testMatch: '*.study.ts',
	workers: 1,
	webServer: {
		command: 'npm run dev -- --host 127.0.0.1 --port 5191 --strictPort',
		url: 'http://127.0.0.1:5191/studies/notebook',
		reuseExistingServer: true
	},
	use: { baseURL: 'http://127.0.0.1:5191', viewport: { width: 1440, height: 960 } },
	projects: [{ name: 'chromium', use: { browserName: 'chromium' } }, { name: 'webkit', use: { browserName: 'webkit' } }]
});
