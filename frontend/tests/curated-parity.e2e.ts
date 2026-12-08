import { expect, test } from '@playwright/test';
import { spawn, type ChildProcess } from 'node:child_process';
import { closeSync, existsSync, mkdirSync, openSync, readFileSync, rmSync } from 'node:fs';
import path from 'node:path';
import { textLines, type PagePlan } from '../src/lib/curated/page-plan';
import {
	CORPUS,
	FRONTEND,
	REPO,
	controlFixture,
	corpusFixture,
	writeJson
} from './curated/fixture-tools.mjs';

/**
 * The parity rig: every drawn line against its composed box, in a real browser
 * (DK0370 step 1; implementation plan §2.1, §5 step 1).
 *
 * The composer broke each line and stored its width from the shipped font
 * tables. This measures what Chromium actually draws — a Range's bounding box in
 * page pixels — and fails when a line is wider than its box by more than 1 px.
 * Titles and body are reported apart, because the static display cuts drift
 * most at the title sizes. A negative control proves the rig can fail.
 *
 * The dev route is a development-only route (`$app/environment`), so this file
 * starts its own `vite dev` instead of using the suite's preview server, and
 * points the route at fixtures it generated, under `harness-local/tmp/`.
 */

const PORT = Number(process.env.CURATED_PARITY_PORT ?? 4191);
const BASE = `http://127.0.0.1:${PORT}`;
const LOG = path.join(REPO, 'harness-local/tmp/curated/vite-dev.log');

// The first `vite dev` on a clean tree compiles the dependency graph, which is
// slower than a test's default budget; the rig's own server gets its own clock.
test.describe.configure({ timeout: 120_000 });
const FIXTURE_DIR = path.join(REPO, 'harness-local/tmp/curated/fixtures');
const COMMITTED_FIXTURE = path.join(FRONTEND, 'src/lib/curated/fixtures/parity-skeleton.json');
/** The composer's own page plan, when the backend lane has written one. */
const COMPOSED_FIXTURE = path.join(FRONTEND, 'src/lib/curated/fixtures/lead.json');

const TITLE_ROLES = new Set(['masthead', 'title', 'heading']);

let server: ChildProcess | undefined;
let corpus: { paragraphs: number; available: number; pages: number } | undefined;
let skeleton: PagePlan;

interface DrawnLine {
	page_n: number;
	role: string;
	cut: string;
	size_px: number;
	stored: number;
	drawn: number;
}

async function startServer(): Promise<void> {
	const log = openSync(LOG, 'w');
	server = spawn(
		process.execPath,
		[
			'node_modules/vite/bin/vite.js',
			'dev',
			'--host',
			'127.0.0.1',
			'--port',
			String(PORT),
			'--strictPort'
		],
		{
			cwd: FRONTEND,
			env: { ...process.env, CURATED_FIXTURE_DIR: FIXTURE_DIR },
			stdio: ['ignore', log, log]
		}
	);
	server.on('exit', () => closeSync(log));
	const deadline = Date.now() + 60_000;
	for (;;) {
		if (Date.now() > deadline) throw new Error(`dev server did not answer on ${BASE}`);
		try {
			const response = await fetch(`${BASE}/dev/curated?fixture=parity-skeleton`);
			if (response.ok) return;
		} catch {
			// Not listening yet.
		}
		await new Promise((resolve) => setTimeout(resolve, 250));
	}
}

test.beforeAll(async () => {
	rmSync(FIXTURE_DIR, { recursive: true, force: true });
	mkdirSync(FIXTURE_DIR, { recursive: true });

	const plan = JSON.parse(readFileSync(COMMITTED_FIXTURE, 'utf8')) as PagePlan;
	skeleton = plan;
	writeJson(path.join(FIXTURE_DIR, 'parity-skeleton.json'), plan);

	const control = controlFixture(plan);
	expect(control.changed, 'the control must differ from the real widths').toBeGreaterThan(0);
	writeJson(path.join(FIXTURE_DIR, 'parity-skeleton-wrong-table.json'), control.plan);

	if (existsSync(CORPUS)) {
		const made = corpusFixture();
		writeJson(path.join(FIXTURE_DIR, 'corpus-200.json'), made.plan);
		console.log(`corpus exclusions: ${JSON.stringify(made.exclusions)}`);
		corpus = {
			paragraphs: made.paragraphs,
			available: made.available,
			pages: made.plan.pages.length
		};
	}

	if (existsSync(COMPOSED_FIXTURE)) {
		writeJson(path.join(FIXTURE_DIR, 'lead.json'), JSON.parse(readFileSync(COMPOSED_FIXTURE, 'utf8')));
	}

	await startServer();
});

test.afterAll(async () => {
	server?.kill();
	rmSync(FIXTURE_DIR, { recursive: true, force: true });
});

/** Every text line the reader drew, in page pixels, with the box it was given. */
async function drawnLines(page: import('@playwright/test').Page, fixture: string): Promise<DrawnLine[]> {
	await page.setViewportSize({ width: 1600, height: 1200 });
	const response = await page.goto(`${BASE}/dev/curated?fixture=${fixture}`);
	expect(response?.status(), `the dev route must answer for ${fixture}`).toBe(200);
	const viewport = page.locator('.curated-viewport');
	await expect(viewport).toBeVisible();
	await page.evaluate(() => document.fonts.ready);

	return page.evaluate(() => {
		const scale = Number(
			document.querySelector<HTMLElement>('.curated-viewport')?.dataset.scale ?? '1'
		);
		const lines: Array<{
			page_n: number;
			role: string;
			cut: string;
			size_px: number;
			stored: number;
			drawn: number;
		}> = [];
		for (const element of document.querySelectorAll<HTMLElement>('.curated-line')) {
			const primitive = element.closest<HTMLElement>('[data-primitive="text"]');
			const pageElement = element.closest<HTMLElement>('[data-page]');
			const range = document.createRange();
			range.selectNodeContents(element);
			const box = range.getBoundingClientRect();
			lines.push({
				page_n: Number(pageElement?.dataset.page ?? '0'),
				role: element.dataset.role ?? '',
				cut: primitive?.dataset.cut ?? '',
				size_px: Number.parseFloat(primitive?.style.fontSize ?? '0'),
				stored: Number(element.dataset.width ?? '0'),
				drawn: box.width / scale
			});
		}
		return lines;
	});
}

/** The cuts the page asked for, and whether the browser loaded them all. */
async function fontReport(
	page: import('@playwright/test').Page
): Promise<Array<{ family: string; faces: number; statuses: string[] }>> {
	return page.evaluate(() => {
		const families = new Set(
			[...document.querySelectorAll<HTMLElement>('[data-primitive="text"]')].map(
				(element) => `curated-${element.dataset.cut ?? ''}`
			)
		);
		return [...families].map((family) => {
			const faces = [...document.fonts].filter(
				(face) => face.family.replace(/["']/g, '') === family
			);
			return { family, faces: faces.length, statuses: faces.map((face) => face.status) };
		});
	});
}

function quantile(sorted: number[], q: number): number {
	if (sorted.length === 0) return 0;
	const index = Math.min(sorted.length - 1, Math.max(0, Math.round((sorted.length - 1) * q)));
	return sorted[index];
}

function report(label: string, lines: DrawnLine[]): void {
	const drift = lines.map((line) => line.drawn - line.stored).sort((a, b) => a - b);
	const round = (value: number) => Math.round(value * 100) / 100;
	console.log(
		`${label}: ${lines.length} lines, drift px min ${round(drift[0] ?? 0)} p50 ${round(
			quantile(drift, 0.5)
		)} p95 ${round(quantile(drift, 0.95))} max ${round(drift.at(-1) ?? 0)}`
	);
}

/**
 * The exit test of step 1: no line wider than its box by more than one pixel.
 * Reports the drift for titles and for body apart (plan §8.0: kerning on, and
 * measured, reported separately).
 */
async function expectParity(page: import('@playwright/test').Page, fixture: string): Promise<void> {
	const fonts = await fontReport(page);
	for (const entry of fonts) {
		expect(entry.faces, `${entry.family} has no @font-face in the reader`).toBeGreaterThan(0);
		expect(entry.statuses, `${entry.family} did not load`).toEqual(
			entry.statuses.map(() => 'loaded')
		);
	}

	const lines = await drawnLines(page, fixture);
	expect(lines.length, `${fixture} drew no text lines`).toBeGreaterThan(0);

	const titles = lines.filter((line) => TITLE_ROLES.has(line.role));
	const body = lines.filter((line) => !TITLE_ROLES.has(line.role));
	report(`${fixture} titles`, titles);
	report(`${fixture} body`, body);

	const offenders = lines.filter((line) => line.drawn - line.stored > 1);
	expect(
		offenders.map(
			(line) =>
				`page ${line.page_n} ${line.role} ${line.cut} ${line.size_px}px: drawn ${line.drawn.toFixed(
					2
				)} > stored ${line.stored} by ${(line.drawn - line.stored).toFixed(2)} px`
		),
		'every drawn line must fit its composed width within 1 px'
	).toEqual([]);
}

test('the drawn line is the composed line', async ({ page }) => {
	await expectParity(page, 'parity-skeleton');
});

test('every composed line is drawn once, in order, as text', async ({ page }) => {
	await drawnLines(page, 'parity-skeleton');

	const pages = await page.locator('.curated-page').count();
	expect(pages, 'the reader draws a page for each page in the plan').toBe(skeleton.pages.length);

	// The document order is the reading order (plan §2.9), so the drawn lines
	// read back as the plan's lines, in the plan's order, with nothing lost.
	const drawn = await page.$$eval('.curated-line', (elements) =>
		elements.map((element) => element.textContent)
	);
	expect(drawn).toEqual(textLines(skeleton).map((line) => line.text));

	// A heading is a heading element, and its level follows its role.
	const headings = await page.$$eval('h1, h2, h3', (elements) =>
		elements.map((element) => `${element.tagName}:${element.getAttribute('data-role')}`)
	);
	expect(headings).toContain('H1:masthead');
	expect(headings).toContain('H2:title');
	expect(headings).toContain('H3:heading');
});

test('the composer’s own lead plan holds parity', async ({ page }) => {
	test.skip(
		!existsSync(COMPOSED_FIXTURE),
		'no src/lib/curated/fixtures/lead.json yet: the composer has not poured the lead'
	);
	await expectParity(page, 'lead');
});

test('the rig fails on widths from the wrong table', async ({ page }) => {
	// The same text, drawn from the same files, with each box measured from the
	// neighbouring cut. Every title line moves by the cut's own error, so a rig
	// that cannot fail cannot pass this.
	const lines = await drawnLines(page, 'parity-skeleton-wrong-table');
	const offenders = lines.filter((line) => line.drawn - line.stored > 1);
	console.log(`control: ${offenders.length} of ${lines.length} lines overflow their box`);
	expect(offenders.length, 'the negative control must fail the 1 px rule').toBeGreaterThan(0);
});

test('the corpus’s longest paragraphs hold parity', async ({ page }) => {
	test.skip(
		!corpus,
		'no harness-local/corpus/real/: the 200-paragraph run waits for the step-3 corpus'
	);
	console.log(
		`corpus: ${corpus!.paragraphs} of ${corpus!.available} paragraphs, ${corpus!.pages} pages`
	);
	const lines = await drawnLines(page, 'corpus-200');
	expect(lines.length).toBeGreaterThan(0);
	const drift = lines.map((line) => line.drawn - line.stored).sort((a, b) => a - b);
	const round = (value: number) => value.toFixed(2);
	console.log(
		`corpus body: ${lines.length} lines, drift px min ${round(drift[0] ?? 0)} p50 ${round(
			quantile(drift, 0.5)
		)} p95 ${round(quantile(drift, 0.95))} max ${round(drift.at(-1) ?? 0)}`
	);

	// The exit test of step 1 (implementation plan §5, step 1): "if a drawn line
	// is wider than its box by more than one pixel on more than one line in two
	// hundred, stop." The browser kerns and the tables do not, and a few of the
	// table's pairs are positive, so this rate is the honest rule on real text.
	// The two lines that break the strict rule are printed, without their text.
	const offenders = lines.filter((line) => line.drawn - line.stored > 1);
	let running = 0;
	const weighted = lines
		.map((line) => {
			running += line.drawn - line.stored;
			return running;
		})
		.at(-1);
	console.log(
		`corpus: ${offenders.length} lines wider than their box by more than 1 px of ${
			lines.length
		} (${offenders
			.slice(0, 5)
			.map((line) => `page ${line.page_n} +${(line.drawn - line.stored).toFixed(2)}`)
			.join(', ')}); net drift ${weighted?.toFixed(1)} px over the run`
	);
	expect(offenders.length, 'more than one line in two hundred is wider than its box').toBeLessThanOrEqual(
		lines.length / 200
	);
});
