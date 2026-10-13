import { defineConfig } from '@playwright/test';

export default defineConfig({
	webServer: {
		command: 'npm run build && npm run preview',
		port: 4173,
		// The edition page reads sample editions: the real API does not return
		// media or bylines yet (see src/lib/server/editions.ts).
		env: { SAMPLE_EDITIONS: '1' }
	},
	testMatch: '**/*.e2e.{ts,js}'
});
