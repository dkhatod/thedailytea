import { defineConfig } from '@playwright/test';

export default defineConfig({
	webServer: [
		{
			// A stand-in for the edition endpoints (see tests/fake-api.mjs).
			command: 'node tests/fake-api.mjs',
			url: 'http://localhost:4180/healthz',
			reuseExistingServer: true
		},
		{
			command: 'npm run build && npm run preview',
			port: 4173,
			env: {
				// Sample editions for the slugs demo, quiet and limited: the real
				// API does not return media or bylines yet.
				SAMPLE_EDITIONS: '1',
				// Any other slug is read from the stand-in API above.
				INTERNAL_API_URL: 'http://localhost:4180'
			}
		}
	],
	// Tests inside a file run in parallel too, not just file against file: the
	// motion suite is sixteen cases that each wait on an animation, and serial
	// execution was most of the frontend job's wall clock.
	//
	// This is safe because the fixture state is already partitioned: the settings
	// test drives SETTINGS_PROFILE so it cannot disturb the edition tests, and the
	// rest only read. Anything that starts mutating shared state must keep to that
	// rule.
	fullyParallel: true,
	// CI runners have four cores; leaving the default (half) leaves two idle.
	workers: process.env.CI ? 4 : undefined,
	// With more than one webServer Playwright no longer infers the base URL, so
	// relative `page.goto('/...')` and cookies need it set here.
	use: { baseURL: 'http://localhost:4173' },
	testMatch: '**/*.e2e.{ts,js}'
});
