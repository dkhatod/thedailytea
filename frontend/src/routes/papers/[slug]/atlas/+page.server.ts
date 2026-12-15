/**
 * The Atlas route: one paper's changing relationships (docs/product-direction.md).
 *
 * The browser only sees this SvelteKit boundary; FastAPI stays internal. While
 * the read path is built, a development-only `?fixture=` serves invented but
 * honest evidence, so the chart can be designed against a year of a paper and
 * against empty and enormous ones.
 */
import { dev } from '$app/env';
import { error, redirect } from '@sveltejs/kit';
import { readEvidence } from '../../../../lib/server/atlasEvidence';
import { FIXTURE_NAMES, fixture, type FixtureName } from '../../../../lib/atlas/fixtures';
import type { PageServerLoad } from './$types';

export const load: PageServerLoad = async (event) => {
	const asked = event.url.searchParams.get('fixture');
	if (dev && asked && (FIXTURE_NAMES as readonly string[]).includes(asked)) {
		return { slug: event.params.slug, evidence: fixture(asked as FixtureName), source: 'fixture' as const };
	}
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const read = await readEvidence(event);
	if (!read.ok) {
		if (read.status === 401) redirect(303, '/login');
		if (read.status === 404 || read.status === 422) error(404, 'Paper not found');
		error(502, 'The Atlas could not read this paper. Try again soon.');
	}
	return { slug: event.params.slug, evidence: read.evidence, source: 'paper' as const };
};
