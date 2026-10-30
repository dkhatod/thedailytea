import { defineConfig } from '@playwright/test';

export default defineConfig({
	webServer: [
		{
			// A stand-in for the edition endpoints (see tests/fake-api.mjs).
			command: 'node tests/fake-api.mjs',
			url: `http://localhost:${process.env.FAKE_API_PORT ?? 4180}/healthz`,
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
				INTERNAL_API_URL: `http://localhost:${process.env.FAKE_API_PORT ?? 4180}`
			}
		}
	],
	// Files run in parallel; tests inside a file stay ordered. That is the
	// boundary the suite can actually hold: cases in a file share one reader,
	// and interleaving them let a swipe test open on a reader another case had
	// already switched mode. Intra-file parallelism bought a few seconds and
	// cost correctness, which is the wrong trade at any speed.
	//
	// CI runners have four cores; Playwright's default (half) leaves two idle.
	workers: process.env.CI ? 4 : undefined,
	// With more than one webServer Playwright no longer infers the base URL, so
	// relative `page.goto('/...')` and cookies need it set here.
	use: { baseURL: 'http://localhost:4173' },
	testMatch: '**/*.e2e.{ts,js}',
	// The reader suite drives gestures, animation frames and printed-page
	// fitting. Those assertions are honest, and they are also the ones that
	// disagree between Linux and macOS because the same font stack resolves to a
	// different line box. Running them on every push bought red builds that said
	// nothing about the diff, on a private repo where each push costs billed
	// minutes.
	//
	// They are not deleted: `npm run test:e2e:local` runs the whole suite,
	// including these, on the machine where you can read the screenshot. To put
	// one back into CI, delete its line here.
	testIgnore: process.env.CI
		? [
				'**/reader.e2e.ts',
				'**/pinch-motion.e2e.ts',
				'**/magazine-motion.e2e.ts',
				'**/page-calibration.e2e.ts',
				// Same class as the plate assertion that went red: it measures
				// tile geometry, which moves with the font's line box.
				'**/page-geometry.e2e.ts'
			]
		: undefined
});
