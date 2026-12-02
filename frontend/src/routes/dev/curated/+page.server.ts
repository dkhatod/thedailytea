/**
 * The walking skeleton, drawn: a page plan read from
 * `src/lib/curated/fixtures/<name>.json` and handed to the renderer unchanged
 * (DK0370 interface item 6). A development route only: in a built app it is
 * a 404, because a page plan reaches the reader through the edition, not a
 * file.
 *
 * `CURATED_FIXTURE_DIR` points the route at another directory, so a rig can
 * draw a plan it generated (the parity rig's corpus run) without committing it.
 */
import { dev } from '$app/env';
import { error } from '@sveltejs/kit';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import type { PagePlan } from '../../../lib/curated/page-plan';
import type { PageServerLoad } from './$types';

// The composer's own walking skeleton (the backend lane writes `lead.json`); the
// parity rig writes its own plans and names them.
const DEFAULT_FIXTURE = 'lead';
const FIXTURE_DIR = path.resolve(
	process.env.CURATED_FIXTURE_DIR ?? path.join(process.cwd(), 'src', 'lib', 'curated', 'fixtures')
);

/** A fixture name, never a path: the directory is the route's own. */
function fileFor(name: string): string {
	if (!/^[a-z0-9-]+$/.test(name)) error(404, 'No such page plan');
	return path.join(FIXTURE_DIR, `${name}.json`);
}

export const load: PageServerLoad = async ({ url }) => {
	if (!dev) error(404, 'Not found');
	const name = url.searchParams.get('fixture') ?? DEFAULT_FIXTURE;
	const file = fileFor(name);
	let plan: PagePlan;
	try {
		plan = JSON.parse(await readFile(file, 'utf8')) as PagePlan;
	} catch {
		error(404, `No page plan named ${name}`);
	}
	// `pictures=proxy` draws the plan the way the READER does (through `/api/pictures` and
	// `/api/cutouts`), so a rig can exercise the real proxy path in a browser. Default `raw`:
	// a fixture with no session draws the urls the plan states (FD1b, ADR-0125).
	const pictures: 'proxy' | 'raw' = url.searchParams.get('pictures') === 'proxy' ? 'proxy' : 'raw';
	return { plan, fixture: name, pictures };
};
