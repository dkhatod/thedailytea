/**
 * The reference, served to the review station as the repository holds it (DK0375).
 *
 * The station compares the engine's pages with the mockup the owner approved in
 * direction (`docs/mockups/curated-edition/edition.html`). That mockup is a plain
 * folder with no build step, and it reaches its fonts with a relative path into
 * `frontend/static/fonts/curated/`. So this route serves **repository-relative**
 * paths: the page is at
 *
 *     /dev/curated/review/reference/docs/mockups/curated-edition/edition.html
 *
 * and the mockup's own `../../../frontend/static/fonts/...` lands here too, on the
 * same files the reader's route ships. Nothing is copied into `static/` — where the
 * mockup would ship to a reader — and no file is transformed.
 *
 * Two directories, and nothing else: the mockup and the curated fonts.
 * A development route only: in a built app it is a 404.
 */
import { dev } from '$app/env';
import { error } from '@sveltejs/kit';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import type { RequestHandler } from './$types';

const REPO = path.resolve(process.cwd(), '..');

/** What the reference may read: its own folder, and the fonts it borrows. */
const ALLOWED = ['docs/mockups/curated-edition', 'frontend/static/fonts'];

const DEFAULT = 'docs/mockups/curated-edition/edition.html';

const TYPES: Record<string, string> = {
	'.html': 'text/html; charset=utf-8',
	'.js': 'text/javascript; charset=utf-8',
	'.mjs': 'text/javascript; charset=utf-8',
	'.css': 'text/css; charset=utf-8',
	'.json': 'application/json; charset=utf-8',
	'.svg': 'image/svg+xml',
	'.png': 'image/png',
	'.woff2': 'font/woff2',
	'.woff': 'font/woff'
};

export const GET: RequestHandler = async ({ params }) => {
	if (!dev) error(404, 'Not found');
	const wanted = params.path || DEFAULT;
	const file = path.resolve(REPO, wanted);
	const inside = ALLOWED.some((prefix) => file.startsWith(path.join(REPO, prefix) + path.sep));
	if (!inside) error(404, 'Not found');
	let body: Buffer;
	try {
		body = await readFile(file);
	} catch {
		error(404, `No reference file named ${wanted}`);
	}
	const type = TYPES[path.extname(file)] ?? 'application/octet-stream';
	return new Response(new Uint8Array(body), {
		headers: { 'content-type': type, 'cache-control': 'no-store' }
	});
};
