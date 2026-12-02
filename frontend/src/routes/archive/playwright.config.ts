import { defineConfig } from '@playwright/test';

export default defineConfig({
	testDir: '.',
	testMatch: 'archive.e2e.ts',
	workers: 1,
	use: { browserName: 'chromium' }
});
