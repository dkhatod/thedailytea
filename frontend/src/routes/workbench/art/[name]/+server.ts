import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { error } from '@sveltejs/kit';
import type { RequestHandler } from './$types';

/**
 * Synthetic art for the workbench (dev only).
 *
 * The reader loads pictures over http(s) only (`safeHref`), so the abstract SVG
 * the workbench generates for fictional sources is served from here instead of
 * being inlined as a data URI.
 */
const ART = path.resolve(
	process.cwd(),
	'..',
	'scripts',
	'composition_workbench',
	'.out',
	'art',
);

export const GET: RequestHandler = async ({ params }) => {
	if (!import.meta.env.DEV) error(404, 'Not found');
	const name = (params.name ?? '').replace(/[^a-z0-9-]/gi, '');
	if (!name) error(404, 'Not found');
	try {
		const svg = await readFile(path.join(ART, `${name}.svg`), 'utf8');
		return new Response(svg, {
			headers: { 'content-type': 'image/svg+xml', 'cache-control': 'no-store' }
		});
	} catch {
		error(404, 'Not found');
	}
};
