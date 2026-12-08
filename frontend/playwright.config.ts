import { defineConfig, devices } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { availableParallelism } from 'node:os';
import { mkdirSync } from 'node:fs';

/**
 * Gecko is the engine that repeatedly disagreed with Chromium here, so it is worth
 * running. It needs one workaround on this machine: Firefox cannot create
 * `~/Library/Application Support/Firefox` (the OS answers EPERM) and exits with
 * "Could not find profile folder". Pointing Cocoa's home at a directory we own gets
 * it launching, with no other change. Set `TDT_FIREFOX=1` to run the suite on Gecko.
 */
function firefoxProject() {
	const home = '/tmp/tdt-firefox-home';
	mkdirSync(`${home}/Library/Application Support/Firefox/Profiles`, { recursive: true });
	return {
		name: 'firefox',
		use: {
			...devices['Desktop Firefox'],
			launchOptions: { env: { ...process.env, CFFIXED_USER_HOME: home } as Record<string, string> }
		}
	};
}

const previewPort = Number(process.env.PREVIEW_PORT ?? 4173);
const fakeApiPort = Number(process.env.FAKE_API_PORT ?? 4180);

function defaultWorkers(): number {
	if (process.platform === 'darwin') {
		try {
			const performance = Number(execFileSync('sysctl', ['-n', 'hw.perflevel0.physicalcpu'], { encoding: 'utf8' }).trim());
			if (Number.isFinite(performance) && performance > 0) return performance;
		} catch {
			// Older macOS has no perflevel0; fall through to the generic rule.
		}
	}
	return Math.max(1, Math.floor(availableParallelism() / 2));
}

export default defineConfig({
	webServer: [
		{
			// A stand-in for the edition endpoints (see tests/fake-api.mjs).
			command: 'node tests/fake-api.mjs',
			url: `http://localhost:${fakeApiPort}/healthz`,
			// A second local lane must not silently read the first lane's fake API.
			// CI has one run per job, where reuse saves a second boot.
			reuseExistingServer: !!process.env.CI
		},
		{
			command: `npm run build && npm run preview -- --port ${previewPort} --strictPort`,
			port: previewPort,
			reuseExistingServer: !!process.env.CI,
			env: {
				// Sample editions for the slugs demo, quiet and limited: the real
				// API does not return media or bylines yet.
				SAMPLE_EDITIONS: '1',
				// Any other slug is read from the stand-in API above.
				INTERNAL_API_URL: `http://localhost:${fakeApiPort}`
			}
		}
	],
	// Files run in parallel; tests inside a file stay ordered. That is the
	// boundary the suite can actually hold: cases in a file share one reader,
	// and interleaving them let a swipe test open on a reader another case had
	// already switched mode. Intra-file parallelism bought a few seconds and
	// cost correctness, which is the wrong trade at any speed.
	//
	// One worker per performance core, measured: a browser case is CPU-bound, and
	// this machine answers 6 performance and 12 efficiency cores. Playwright's
	// default (half the logical CPUs) runs 9, which oversubscribed the fast cores,
	// made the run slower (167s against 137s) and flaked the reader's paint-ready
	// assertions. `TDT_WORKERS` overrides it for a machine of another shape.
	workers: Number(process.env.TDT_WORKERS) || (process.env.CI ? 4 : defaultWorkers()),
	// With more than one webServer Playwright no longer infers the base URL, so
	// relative `page.goto('/...')` and cookies need it set here.
	use: { baseURL: `http://localhost:${previewPort}` },
	// No projects means one default Chromium run, which is what the scripts expect.
	// Firefox is opt-in so a regression hunt on Gecko never doubles everyone's run.
	projects: process.env.TDT_FIREFOX ? [firefoxProject()] : undefined,
	testMatch: '**/*.e2e.{ts,js}',
	// The reader suite drives gestures, animation frames and printed-page
	// fitting. Those assertions are honest, and they are also the ones that
	// disagree between Linux and macOS because the same font stack resolves to a
	// different line box. Running them on every push bought red builds that said
	// nothing about the diff, on a private repo where each push costs billed
	// minutes.
	//
	// This list is the definition of *CI-eligible*: the `e2e` job in
	// `verify.yml` runs the `@smoke` subset, `nightly.yml` runs everything this
	// list leaves in, and a file here runs only on a developer machine (where
	// that developer can read the screenshot).
	//
	// They are not deleted: `npm run test:e2e:local` runs the whole suite,
	// including these. To put one back into CI, delete its line here.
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
