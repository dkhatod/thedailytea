#!/usr/bin/env node
/**
 * The contact sheet (implementation plan §5 step 1, §6 item 4): one PNG of every
 * page of a page plan, laid out as a grid at page scale, so the owner can judge
 * the static cuts on a whole edition at once.
 *
 * It draws the development route (`/dev/curated`), which means it needs a dev
 * server: it starts one unless `--base-url` names a running one.
 *
 *   node scripts/curated-contact-sheet.mjs
 *   node scripts/curated-contact-sheet.mjs --fixture skeleton --columns 2
 *
 * Viewport, page count and output path are printed, because a contact sheet
 * without its size is a picture of nothing in particular.
 */
import { spawn } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { statSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright';

const FRONTEND = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const REPO = path.resolve(FRONTEND, '..');
const PORT = Number(process.env.CURATED_SHEET_PORT ?? 4193);

const PAGE_W = 794; // page kit §2: the A4 frame at 96 dpi
const PAGE_H = 1123;
const GAP = 24;
const PAD = 24;

function arg(name, fallback) {
	const index = process.argv.indexOf(`--${name}`);
	return index === -1 ? fallback : process.argv[index + 1];
}

const fixture = arg('fixture', 'parity-skeleton');
const columns = Number(arg('columns', 3));
const out = path.resolve(
	REPO,
	arg('out', `harness-local/shots/curated/${fixture}-contact-sheet.png`)
);
const fixtureDir = path.resolve(
	REPO,
	arg('fixture-dir', path.join(FRONTEND, 'src/lib/curated/fixtures'))
);

async function startDevServer() {
	const child = spawn(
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
		{ cwd: FRONTEND, env: { ...process.env, CURATED_FIXTURE_DIR: fixtureDir }, stdio: 'ignore' }
	);
	const base = `http://127.0.0.1:${PORT}`;
	for (let attempt = 0; attempt < 240; attempt += 1) {
		try {
			const response = await fetch(`${base}/dev/curated?fixture=${fixture}`);
			if (response.ok) return { base, child };
		} catch {
			// Not listening yet.
		}
		await new Promise((resolve) => setTimeout(resolve, 250));
	}
	child.kill();
	throw new Error(`dev server did not answer on ${base}`);
}

const running = arg('base-url', null);
const server = running ? null : await startDevServer();
const base = running ?? server.base;

const browser = await chromium.launch();
try {
	const page = await browser.newPage({
		viewport: { width: columns * PAGE_W + (columns - 1) * GAP + 2 * PAD, height: PAGE_H },
		deviceScaleFactor: 1
	});
	const response = await page.goto(`${base}/dev/curated?fixture=${fixture}`);
	if (!response?.ok()) throw new Error(`no page plan named ${fixture} (${response?.status()})`);
	await page.evaluate(() => document.fonts.ready);
	const pages = Number(await page.locator('main.curated-dev').getAttribute('data-pages'));

	// The grid: the reader's one transform is removed, so every page prints at
	// page scale; the frame never changes size, only the arrangement does.
	await page.evaluate(
		({ columns, gap, pad, pageW }) => {
			const viewport = document.querySelector('.curated-viewport');
			viewport.style.display = 'block';
			viewport.style.width = 'auto';
			viewport.style.height = 'auto';
			viewport.style.overflow = 'visible';
			viewport.style.padding = `${pad}px`;
			viewport.style.background = '#f2f2f0';
			const pages = document.querySelector('.curated-pages');
			pages.style.display = 'grid';
			pages.style.gridTemplateColumns = `repeat(${columns}, ${pageW}px)`;
			pages.style.gap = `${gap}px`;
			pages.style.transform = 'none';
			pages.style.width = 'auto';
			pages.style.height = 'auto';
		},
		{ columns, gap: GAP, pad: PAD, pageW: PAGE_W }
	);
	await page.locator('.curated-page').first().waitFor();

	mkdirSync(path.dirname(out), { recursive: true });
	// The grid, not the document: the sheet is the pages, and the page is bigger
	// than a viewport at page scale.
	const sheet = page.locator('.curated-viewport');
	await sheet.screenshot({ path: out });

	const { width, height } = await sheet.evaluate((element) => ({
		width: element.scrollWidth,
		height: element.scrollHeight
	}));
	const bytes = statSync(out).size;
	console.log(`contact sheet: ${fixture}, ${pages} pages, ${columns} columns`);
	console.log(`viewport: ${width} × ${height} CSS px at device scale 1 (one page ${PAGE_W} × ${PAGE_H})`);
	console.log(`wrote ${path.relative(REPO, out)} (${Math.round(bytes / 1024)} KB)`);
} finally {
	await browser.close();
	server?.child.kill();
}
