import { expect, test } from '@playwright/test';
import { execFileSync, spawn, type ChildProcess } from 'node:child_process';
import { closeSync, existsSync, mkdirSync, openSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { FRONTEND, REPO, writeJson } from './curated/fixture-tools.mjs';

/**
 * The review station, end to end (DK0375): the owner's one place to read every
 * composed page, and the team's view after a composer change.
 *
 * Nothing is committed, so this file builds its own bundles with the one command into a
 * scratch directory and points the station at them. It then proves the station draws what
 * the bundle holds and nothing else: every page of every fixture edition is turned to and
 * its item set is compared with the page plan's own; the refusals, the reference URL, the
 * owner's notes and a 390 px screen are proved too.
 */

const PORT = Number(process.env.CURATED_REVIEW_PORT ?? 4192);
const BASE = `http://127.0.0.1:${PORT}`;
const LOG = path.join(REPO, 'harness-local/tmp/curated/review-dev.log');
/** The scratch directory this rig builds and serves: never the owner's. */
const DIR = path.join(REPO, 'harness-local/tmp/curated/review');
const REFUSE = 'refused-day';
const REFUSAL = 'the body holds a `image` block: step 2 pours nothing';

test.describe.configure({ timeout: 180_000 });

interface Bundle {
	schema_version: string;
	edition_id: string;
	label: string;
	kind: string;
	reason_text: Record<string, { says: string; control: string }>;
	frames: Array<{
		frame: { frame_id: string };
		plan: { pages: Array<{ n: number; primitives: Array<{ item_id?: string | null }> }> } | null;
		refusal: string | null;
	}>;
	editorial: { features: Array<{ item_id: string; reasons: Array<{ code: string }> }> };
	items: Record<string, { title: string }>;
}

let server: ChildProcess | undefined;
const bundles = new Map<string, Bundle>();

/** The item set a page plan states: what the drawn page must show, each item once. */
function planned(bundle: Bundle, frameId: string, pageN: number): string[] {
	const frame = bundle.frames.find((entry) => entry.frame.frame_id === frameId);
	const page = frame?.plan?.pages.find((entry) => entry.n === pageN);
	return [...new Set((page?.primitives ?? []).map((entry) => entry.item_id).filter(Boolean))].sort();
}

async function startServer(): Promise<void> {
	const log = openSync(LOG, 'w');
	server = spawn(
		process.execPath,
		['node_modules/vite/bin/vite.js', 'dev', '--host', '127.0.0.1', '--port', String(PORT), '--strictPort'],
		{
			cwd: FRONTEND,
			env: { ...process.env, CURATED_FIXTURE_DIR: DIR },
			stdio: ['ignore', log, log]
		}
	);
	server.on('exit', () => closeSync(log));
	const deadline = Date.now() + 60_000;
	for (;;) {
		if (Date.now() > deadline) throw new Error(`dev server did not answer on ${BASE}`);
		try {
			const response = await fetch(`${BASE}/dev/curated/review`);
			if (response.ok) return;
		} catch {
			// Not listening yet.
		}
		await new Promise((resolve) => setTimeout(resolve, 250));
	}
}

/** Build the bundles the station reads, with the command the owner runs. */
function build(): void {
	execFileSync('uv', ['run', 'python', '-m', 'app.curated.dev.review', '--out', DIR], {
		cwd: REPO,
		stdio: 'pipe'
	});
}

test.beforeAll(async () => {
	// The first `vite dev` on a clean tree compiles the dependency graph.
	test.setTimeout(180_000);
	rmSync(DIR, { recursive: true, force: true });
	mkdirSync(DIR, { recursive: true });
	build();

	// A refusal is part of what the station must show, and no fixture refuses today.
	const index = JSON.parse(readFileSync(path.join(DIR, 'review-index.json'), 'utf8'));
	for (const entry of index.editions) {
		bundles.set(entry.edition_id, JSON.parse(readFileSync(path.join(DIR, `${entry.edition_id}.json`), 'utf8')));
	}
	const sample = [...bundles.values()][0];
	const refused = structuredClone(sample);
	refused.edition_id = REFUSE;
	refused.label = 'A refused day';
	refused.frames = refused.frames.map((frame) => ({ ...frame, plan: null, refusal: REFUSAL }));
	writeJson(path.join(DIR, `${REFUSE}.json`), refused);
	index.editions.push({
		...index.editions[0],
		edition_id: REFUSE,
		label: refused.label,
		private: false,
		kind: 'fixture',
		pages: Object.fromEntries(refused.frames.map((frame) => [frame.frame.frame_id, null])),
		refusal: REFUSAL,
		badness: null,
		findings: 0
	});
	writeJson(path.join(DIR, 'review-index.json'), index);

	await startServer();
});

test.afterAll(async () => {
	server?.kill();
	rmSync(DIR, { recursive: true, force: true });
});

/**
 * Console and page errors for one case, excluding the reference mockup's own.
 *
 * `docs/mockups/curated-edition/days.js` is written for `days.html` and crashes on
 * `#back` in `edition.html`: a defect of the mockup, present whenever that page is
 * opened, and not the station's. The station's own errors are all still collected.
 */
function watch(page: import('@playwright/test').Page): string[] {
	const errors: string[] = [];
	const theirs = '/dev/curated/review/reference/';
	page.on('console', (message) => {
		if (message.type() !== 'error') return;
		if (message.location().url.includes(theirs)) return;
		// A real day's pictures are fetched from the publishers' own hosts, and a 401 from a
		// host this machine is not allowed to read is not a defect of the station: the reader
		// draws the alt box, which is the recovery state. Page errors are still collected.
		if (message.text().startsWith('Failed to load resource')) return;
		errors.push(message.text());
	});
	page.on('pageerror', (error) => {
		if ((error.stack ?? '').includes(theirs)) return;
		errors.push(error.message);
	});
	return errors;
}

/** Open a station page, and wait until it is interactive: a click before this is lost. */
async function open(page: import('@playwright/test').Page, url: string) {
	const response = await page.goto(url);
	await page.locator('.station[data-hydrated="true"]').waitFor();
	return response;
}

/** Every page the stage drew, with the item ids its hit targets name. */
async function drawn(
	page: import('@playwright/test').Page
): Promise<Array<{ n: number; items: string[] }>> {
	return page.evaluate(() =>
		[...document.querySelectorAll<HTMLElement>('figure[data-page]')].map((plate) => ({
			n: Number(plate.dataset.page),
			items: [
				...new Set(
					[...plate.querySelectorAll<HTMLElement>('.hit[data-item]')]
						.map((hit) => hit.dataset.item ?? '')
						.filter(Boolean)
				)
			].sort()
		}))
	);
}

/** Turn to every page, collecting what each spread drew, and prove the count. */
async function turnAll(page: import('@playwright/test').Page): Promise<Map<number, string[]>> {
	const seen = new Map<number, string[]>();
	for (;;) {
		for (const spread of await drawn(page)) seen.set(spread.n, spread.items);
		const next = page.getByRole('button', { name: 'Next page' });
		if ((await next.count()) === 0 || (await next.isDisabled())) return seen;
		await next.click();
	}
}

test('the station says when its bundles were built, and from which commit', async ({ page }) => {
	// A stale bundle is a picture of another tree (the manager's review of the real day):
	// the index and the edition page both state the build time and the commit it came from.
	const errors = watch(page);
	await open(page, `${BASE}/dev/curated/review`);
	const index = JSON.parse(readFileSync(path.join(DIR, 'review-index.json'), 'utf8'));
	expect(Date.parse(index.built_at), 'the builder stamps its bundles').not.toBeNaN();
	expect(index.git_sha, 'the builder names the commit').toMatch(/^[0-9a-f]{7,40}$|^unknown$/);
	const stamp = page.locator('[data-built]').first();
	await expect(stamp).toContainText('Built');
	await expect(stamp).toHaveAttribute('data-built', index.built_at);
	await expect(stamp).toContainText(index.git_sha);

	await open(page, `${BASE}/dev/curated/review/${[...bundles.keys()][0]}`);
	await expect(page.locator('footer [data-built]')).toHaveAttribute('data-built', index.built_at);
	expect(errors).toEqual([]);
});

test('the index lists every bundle, and marks a private day', async ({ page }) => {
	const errors = watch(page);
	const response = await open(page, `${BASE}/dev/curated/review`);
	expect(response?.status()).toBe(200);
	const rows = page.locator('tr[data-edition]');
	await expect(rows).toHaveCount(bundles.size + 1);
	for (const bundle of bundles.values()) {
		const row = page.locator(`tr[data-edition="${bundle.edition_id}"]`);
		await expect(row).toHaveCount(1);
		await expect(row.locator('a')).toHaveText(bundle.label);
		for (const frame of bundle.frames) {
			await expect(row).toContainText(String(frame.plan?.pages.length ?? 0));
		}
		await expect(row).toHaveAttribute('data-private', String(bundle.kind === 'real'));
	}
	await expect(page.locator(`tr[data-edition="${REFUSE}"]`)).toContainText(REFUSAL);
	await expect(page.locator('.source')).toContainText('harness-local/tmp/curated/review');
	expect(errors).toEqual([]);
});

test('an empty station states the one command that fills it', async ({ page }) => {
	const errors = watch(page);
	const empty = path.join(REPO, 'harness-local/tmp/curated/empty-review');
	rmSync(empty, { recursive: true, force: true });
	mkdirSync(empty, { recursive: true });
	// A second server, because the directory is decided when it starts.
	const port = PORT + 7;
	const log = openSync(path.join(REPO, 'harness-local/tmp/curated/empty-review.log'), 'w');
	const other = spawn(
		process.execPath,
		['node_modules/vite/bin/vite.js', 'dev', '--host', '127.0.0.1', '--port', String(port), '--strictPort'],
		{ cwd: FRONTEND, env: { ...process.env, CURATED_FIXTURE_DIR: empty }, stdio: ['ignore', log, log] }
	);
	try {
		const deadline = Date.now() + 60_000;
		for (;;) {
			if (Date.now() > deadline) throw new Error('the empty station did not answer');
			try {
				if ((await fetch(`http://127.0.0.1:${port}/dev/curated/review`)).ok) break;
			} catch {
				// Not listening yet.
			}
			await new Promise((resolve) => setTimeout(resolve, 250));
		}
		await open(page, `http://127.0.0.1:${port}/dev/curated/review`);
		await expect(page.locator('[data-empty]')).toBeVisible();
		await expect(page.locator('[data-empty] pre')).toContainText(
			'uv run python -m app.curated.dev.review'
		);
		await expect(page.locator('[data-empty]')).toContainText('harness-local/tmp/curated/empty-review');
	} finally {
		other.kill();
		closeSync(log);
		rmSync(empty, { recursive: true, force: true });
	}
	expect(errors).toEqual([]);
});

test('every page of every fixture edition draws exactly the plan’s items', async ({ page }) => {
	test.setTimeout(180_000);
	const errors = watch(page);
	for (const bundle of bundles.values()) {
		// A private day is real sources' text and may refuse to compose; the fixtures are the
		// seven the mockup converted, and every one of them must draw its plan.
		if (bundle.kind !== 'fixture') continue;
		const response = await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}`);
		expect(response?.status(), `${bundle.edition_id} must open`).toBe(200);
		const frame = bundle.frames.find((entry) => entry.frame.frame_id === 'a4');
		expect(frame?.plan, `${bundle.edition_id} composed its A4 pages`).not.toBeNull();
		const seen = await turnAll(page);
		const pages = frame!.plan!.pages;
		expect([...seen.keys()].sort((a, b) => a - b)).toEqual(pages.map((entry) => entry.n));
		for (const entry of pages) {
			expect(seen.get(entry.n), `${bundle.edition_id} page ${entry.n}`).toEqual(
				planned(bundle, 'a4', entry.n)
			);
		}
	}
	expect(errors).toEqual([]);
});

test('the phone frame draws its own page plan, not the A4 one', async ({ page }) => {
	const errors = watch(page);
	const bundle = bundles.get('days-reading')!;
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}`);
	const a4 = bundle.frames.find((entry) => entry.frame.frame_id === 'a4')!;
	const phone = bundle.frames.find((entry) => entry.frame.frame_id === 'phone')!;
	await page.getByRole('button', { name: 'phone' }).click();
	await expect(page.locator('.stage')).toHaveAttribute('data-frame', 'phone');
	const seen = await turnAll(page);
	expect(seen.size).toBe(phone.plan!.pages.length);
	expect(seen.size).toBeGreaterThan(a4.plan!.pages.length);
	for (const entry of phone.plan!.pages) {
		expect(seen.get(entry.n)).toEqual(planned(bundle, 'phone', entry.n));
	}
	expect(errors).toEqual([]);
});

test('clicking a primitive explains its item, its block and its reasons', async ({ page }) => {
	const errors = watch(page);
	const bundle = bundles.get('material-weekend')!;
	const first = bundle.frames.find((entry) => entry.frame.frame_id === 'a4')!.plan!.pages[0];
	const itemId = first.primitives
		.map((primitive) => primitive.item_id)
		.find((id) => id && bundle.editorial.features.some((feature) => feature.item_id === id));
	expect(itemId, 'page 1 must print a feature').toBeTruthy();
	const feature = bundle.editorial.features.find((entry) => entry.item_id === itemId)!;
	const reason = bundle.reason_text[feature.reasons[0].code];
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}`);
	await page.locator(`.hit[data-item="${itemId}"]`).first().click();
	const inspector = page.locator('.inspector');
	await expect(inspector).toContainText(bundle.items[itemId!].title);
	await expect(inspector).toContainText('set by');
	await expect(inspector).toContainText('Primitive');
	await expect(inspector).toContainText(feature.reasons[0].code);
	await expect(inspector.locator('.says').first()).toContainText(
		reason.says.split('{')[0].trim().slice(0, 20)
	);
	expect(errors).toEqual([]);
});

test('the fit overlay draws the slack the composer recorded', async ({ page }) => {
	const errors = watch(page);
	const bundle = bundles.get('material-weekend')!;
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=3`);
	await page.getByRole('button', { name: 'Fit' }).click();
	const slack = page.locator('.slack[data-slack]');
	await expect(slack.first()).toBeVisible();
	const shown = await slack.first().getAttribute('data-slack');
	const page3 = bundle.frames
		.find((entry) => entry.frame.frame_id === 'a4')!
		.plan!.pages.find((entry) => entry.n === 3) as unknown as { slack_px: number };
	expect(Number(shown)).toBe(page3.slack_px);
	await expect(page.locator('.column').first()).toBeVisible();
	expect(errors).toEqual([]);
});

test('the reference serves the mockup and the fonts it borrows', async ({ request }) => {
	const page = await request.get(
		`${BASE}/dev/curated/review/reference/docs/mockups/curated-edition/edition.html`
	);
	expect(page.status()).toBe(200);
	expect(page.headers()['content-type']).toContain('text/html');
	const body = await page.text();
	expect(body).toContain('The Daily Tea');
	expect(body, 'the mockup must read ?edition=<key>&page=<n>').toContain('URLSearchParams');

	const font = await request.get(
		`${BASE}/dev/curated/review/reference/frontend/static/fonts/curated/newsreader-400-opsz16.woff2`
	);
	expect(font.status(), 'the mockup’s fonts come through the same route').toBe(200);
	expect(font.headers()['content-type']).toContain('font/woff2');

	// And nothing outside those two directories, by any spelling of the path.
	for (const path of [
		'backend/app/curated/flow/book.py',
		'docs/mockups/curated-edition/../../../backend/pyproject.toml',
		'frontend/package.json'
	]) {
		const refused = await request.get(
			`${BASE}/dev/curated/review/reference/${path.replaceAll('../', '%2e%2e%2f')}`
		);
		expect(refused.status(), path).toBe(404);
	}
});

test('the reference opens on the same edition and page, by URL', async ({ page }) => {
	const errors = watch(page);
	await open(page, `${BASE}/dev/curated/review/days-reading?page=3`);
	await page.getByRole('button', { name: 'Reference' }).click();
	const panel = page.locator('.reference');
	await expect(panel).toBeVisible();
	const frame = panel.locator('iframe');
	await expect(frame).toHaveAttribute('data-edition', 'reading');
	await expect(frame).toHaveAttribute('data-page', '3');
	// The mockup took the URL: its own state says which edition and which page.
	await page.waitForFunction(() => {
		const box = document.querySelector<HTMLIFrameElement>('.reference iframe');
		const state = (box?.contentWindow as unknown as { __mock?: { state: { edition: string; index: number } } })
			?.__mock?.state;
		return state?.edition === 'reading' && state.index === 2;
	});
	const chosen = page.frameLocator('.reference iframe').locator('#picker button[aria-pressed="true"]');
	await expect(chosen).toHaveText('Reading day');
	const fonts = await page
		.frameLocator('.reference iframe')
		.locator('body')
		.evaluate(() => [...document.fonts].filter((face) => face.status === 'loaded').length);
	expect(fonts, 'the reference must not draw in fallback type').toBeGreaterThan(0);
	expect(errors).toEqual([]);
});

test('a private day has no reference, and says so', async ({ page }) => {
	const privateDay = [...bundles.values()].find((bundle) => bundle.kind === 'real');
	test.skip(!privateDay, 'the private corpus is not in this clone');
	const errors = watch(page);
	await open(page, `${BASE}/dev/curated/review/${privateDay!.edition_id}`);
	await page.getByRole('button', { name: 'Reference' }).click();
	await expect(page.locator('.reference .warn')).toContainText('private day');
	await expect(page.locator('.reference iframe')).toHaveCount(0);
	expect(errors).toEqual([]);
});

test('the owner writes a note on a page, and it is kept in notes.json', async ({ page }) => {
	const errors = watch(page);
	const bundle = bundles.get('days-quiet')!;
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);
	const box = page.locator('.notes');
	await expect(box).toContainText('on page 2');
	const text = 'The foot of this page is too empty — the picture could grow.';
	await box.locator('textarea').fill(text);
	await box.locator('[data-note-save]').click();
	await expect(box.locator('[data-note-state="saved"]')).toBeVisible();

	const notebook = JSON.parse(readFileSync(path.join(DIR, 'notes.json'), 'utf8'));
	const mine = notebook.notes.find(
		(note: { edition_id: string; page_n: number }) =>
			note.edition_id === bundle.edition_id && note.page_n === 2
	);
	expect(mine.text, 'the lanes read exactly what he wrote').toBe(text);
	expect(notebook.schema_version).toBe('review-notes/1');

	// It is still there after a reload, and the index counts it.
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);
	await expect(page.locator('.notes textarea')).toHaveValue(text);
	await open(page, `${BASE}/dev/curated/review`);
	await expect(page.locator(`tr[data-edition="${bundle.edition_id}"] [data-notes]`)).toHaveText('1');

	// Clearing the box removes the note: that is how he takes one back.
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);
	await page.locator('.notes textarea').fill('');
	await page.locator('[data-note-save]').click();
	await expect(page.locator('.notes [data-note-state="saved"]')).toBeVisible();
	const after = JSON.parse(readFileSync(path.join(DIR, 'notes.json'), 'utf8'));
	expect(after.notes.some((note: { edition_id: string }) => note.edition_id === bundle.edition_id)).toBe(
		false
	);
	expect(errors).toEqual([]);
});

test('a real day composes, and its pictures draw the image the plan names', async ({ page }) => {
	const errors = watch(page);
	const bundle = bundles.get('heavy-2026-11-14');
	test.skip(!bundle, 'the private corpus is not here');
	await open(page, `${BASE}/dev/curated/review/heavy-2026-11-14`);

	// The day is composed, not refused: a real body's pictures and lists print.
	await expect(page.locator('[data-refusal]')).toHaveCount(0);
	await expect(page.locator('figure[data-page]').first()).toBeVisible();

	// A picture primitive whose plan states a url draws it, covering its box.
	await open(page, `${BASE}/dev/curated/review/heavy-2026-11-14?page=3`);
	const image = page.locator('.curated-picture img.curated-image').first();
	await expect(image).toHaveAttribute('src', /^https?:\/\//);
	// A picture that only *names* a url is not a drawn picture: the station has no reader
	// session, so a proxied url would be a 401 and an empty box (the regression this pins).
	await expect
		.poll(() => image.evaluate((node: HTMLImageElement) => node.naturalWidth), { timeout: 15_000 })
		.toBeGreaterThan(0);
	const fit = await image.evaluate((node) => getComputedStyle(node).objectFit);
	expect(fit, 'the plan box is law: the picture covers it').toBe('cover');
	const sizes = await image.evaluate((node: HTMLImageElement) => ({
		image: node.getBoundingClientRect(),
		box: (node.parentElement as HTMLElement).getBoundingClientRect(),
		parent: node.parentElement as HTMLElement
	}));
	// The image fills the box the plan stated; the box does not move for it (1 px border).
	expect(Math.abs(sizes.image.width - sizes.box.width)).toBeLessThan(3);
	expect(Math.abs(sizes.image.height - sizes.box.height)).toBeLessThan(3);
	expect(errors).toEqual([]);
});

test('no drawn picture stands outside the box the plan gave it', async ({ page }) => {
	// The plan's box is law (manager's review of the real day, item 3): the image is clipped
	// to the primitive's box, so it can never cover the words of the item under it. Every
	// page of the real day that draws a picture is opened and measured.
	const errors = watch(page);
	const bundle = bundles.get('heavy-2026-11-14');
	test.skip(!bundle, 'the private corpus is not here');
	const frame = bundle.frames[0];
	const withPictures = (frame.plan?.pages ?? [])
		.filter((entry) => entry.primitives.some((one) => one.type === 'picture'))
		.map((entry) => entry.n);
	expect(withPictures.length, 'the day draws pictures').toBeGreaterThan(0);

	const outside: Array<{ page: number; box: string; image: string }> = [];
	for (const n of withPictures) {
		await open(page, `${BASE}/dev/curated/review/heavy-2026-11-14?page=${n}`);
		const bad = await page.evaluate((pageN) => {
			const pageEl = document.querySelector(`figure[data-page="${pageN}"]`) as HTMLElement | null;
			const boxes = [...(pageEl?.querySelectorAll('.curated-picture') ?? [])] as HTMLElement[];
			const found: Array<{ page: number; box: string; image: string }> = [];
			for (const one of boxes) {
				const image = one.querySelector('img');
				if (!image) continue;
				const rect = image.getBoundingClientRect();
				const box = one.getBoundingClientRect();
				const slack = 1.5; // a border is a drawn line, not content
				if (
					rect.top < box.top - slack ||
					rect.left < box.left - slack ||
					rect.bottom > box.bottom + slack ||
					rect.right > box.right + slack
				) {
					found.push({
						page: pageN,
						box: `${Math.round(box.width)}x${Math.round(box.height)}`,
						image: `${Math.round(rect.width)}x${Math.round(rect.height)}`
					});
				}
			}
			return found;
		}, n);
		outside.push(...bad);
	}
	expect(outside, 'a picture drawn past its primitive box').toEqual([]);
	expect(errors).toEqual([]);
});

test('the owner answers each feature with one tap, and the answer survives a reload', async ({
	page
}) => {
	const errors = watch(page);
	const bundle = bundles.get('days-quiet')!;
	const feature = bundle.editorial.features[0].item_id;
	const title = bundle.items[feature].title;
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);

	// One line per feature the editor chose, with the feature's own title on it.
	const panel = page.locator('.side > .verdicts');
	await expect(panel).toContainText('Would you have featured these?');
	const row = panel.locator(`li[data-feature="${feature}"]`);
	await expect(row).toContainText(title);
	await expect(row).toHaveAttribute('data-verdict', 'none');

	// One tap: the answer is pressed, written down, and stated in words.
	await row.locator('button[data-answer="right-to-feature"]').click();
	await expect(row).toHaveAttribute('data-verdict', 'right-to-feature');
	await expect(row.locator('button[data-answer="right-to-feature"]')).toHaveAttribute(
		'aria-pressed',
		'true'
	);
	await expect(row.locator('.said')).toContainText('right to feature');
	await expect(page.locator('[data-verdict-state="saved"]')).toBeVisible();

	const book = JSON.parse(readFileSync(path.join(DIR, 'verdicts.json'), 'utf8'));
	expect(book.schema_version).toBe('review-verdicts/1');
	const mine = book.verdicts.find(
		(entry: { edition: string; item_id: string }) =>
			entry.edition === bundle.edition_id && entry.item_id === feature
	);
	expect(mine.verdict, 'the lanes read exactly the answer he gave').toBe('right-to-feature');
	expect(Number.isNaN(Date.parse(mine.at))).toBe(false);

	// It is still there after a reload.
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);
	await expect(page.locator(`.side > .verdicts li[data-feature="${feature}"]`)).toHaveAttribute(
		'data-verdict',
		'right-to-feature'
	);

	// Keyboard: the second answer is a native button, so Enter chooses it.
	const other = page.locator(`.side > .verdicts li[data-feature="${feature}"] button[data-answer="would-not-have"]`);
	await other.focus();
	await page.keyboard.press('Enter');
	await expect(page.locator(`.side > .verdicts li[data-feature="${feature}"]`)).toHaveAttribute(
		'data-verdict',
		'would-not-have'
	);

	// The inspector asks about the features of the page it explains.
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}?page=2`);
	await expect(page.locator('.inspector .verdicts')).toContainText('The editor featured these');

	// Tapping the answer he gave takes it back: no line is left behind.
	const again = page.locator(`.side > .verdicts li[data-feature="${feature}"] button[data-answer="would-not-have"]`);
	await again.click();
	await expect(page.locator(`.side > .verdicts li[data-feature="${feature}"]`)).toHaveAttribute(
		'data-verdict',
		'none'
	);
	const after = JSON.parse(readFileSync(path.join(DIR, 'verdicts.json'), 'utf8'));
	expect(
		after.verdicts.some(
			(entry: { edition: string; item_id: string }) =>
				entry.edition === bundle.edition_id && entry.item_id === feature
		)
	).toBe(false);
	expect(errors).toEqual([]);
});

test('a refused compose is shown as its reason, never as a blank page', async ({ page }) => {
	const errors = watch(page);
	await open(page, `${BASE}/dev/curated/review/${REFUSE}`);
	await expect(page.locator('[data-refusal]')).toBeVisible();
	await expect(page.locator('[data-refusal]')).toContainText(REFUSAL);
	await expect(page.locator('figure[data-page]')).toHaveCount(0);
	expect(errors).toEqual([]);
});

test('on a 390 × 844 screen one page is drawn, and it turns', async ({ page }) => {
	const errors = watch(page);
	await page.setViewportSize({ width: 390, height: 844 });
	const bundle = bundles.get('days-quiet')!;
	await open(page, `${BASE}/dev/curated/review/${bundle.edition_id}`);
	await expect.poll(async () => (await drawn(page)).length).toBe(1);
	await expect(page.locator('.inspector')).toBeVisible();
	await page.getByRole('button', { name: 'Next page' }).click();
	await expect.poll(async () => (await drawn(page)).length).toBe(1);
	await expect(page.locator('.position')).not.toHaveAttribute('data-position', '1 of 3');
	expect(errors).toEqual([]);
});
