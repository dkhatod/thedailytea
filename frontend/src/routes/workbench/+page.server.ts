import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { error } from '@sveltejs/kit';
import { toEdition } from '../../lib/layout/adapt';
import type { PageServerLoad } from './$types';

/**
 * The composition workbench dashboard (dev only).
 *
 * The workbench composes in Python and writes edition documents; this route is
 * the review surface. It reads them from disk and hands one to the reader's own
 * page components, so what you see is the production renderer drawing
 * experiment output — not a second, drifting renderer of our own.
 *
 * Nothing here touches the database, the API or the network, and the route does
 * not exist in a production build.
 */

const OUT = path.resolve(
	process.cwd(),
	'..',
	'scripts',
	'composition_workbench',
	'.out',
);

interface IndexExperiment {
	name: string;
	label: string;
	caveat: string;
	status: string;
	pages: number;
	placements: number;
	problems: string[];
	decisions: string[];
	warnings: string[];
	edition: string;
	fill: {
		rows_per_page: number;
		pages: number;
		short: { page: string; used: number; blank: number }[];
		blank_rows: number;
		wasted_outside_last: number;
	};
}

interface IndexFile {
	scenario: {
		name: string;
		blurb: string;
		origin: string;
		stories: number;
		sources: number;
		sections: number;
	};
	generated_at: string;
	experiments: IndexExperiment[];
}

async function readIndex(): Promise<IndexFile | null> {
	try {
		return JSON.parse(await readFile(path.join(OUT, 'index.json'), 'utf8')) as IndexFile;
	} catch {
		return null;
	}
}

export const load: PageServerLoad = async ({ url }) => {
	if (!import.meta.env.DEV) error(404, 'Not found');
	const index = await readIndex();
	if (!index) {
		return {
			index: null,
			chosen: null,
			edition: null,
			prefs: null,
			missing: 'Run `make workbench` to compose a scenario. Nothing is on disk yet.'
		};
	}
	const wanted = url.searchParams.get('experiment') ?? index.experiments[0]?.name ?? '';
	const chosen = index.experiments.find((entry) => entry.name === wanted) ?? index.experiments[0];
	if (!chosen) {
		return { index, chosen: null, edition: null, prefs: null, missing: 'No experiments recorded.' };
	}
	// The experiment's own file is untrusted local JSON: `toEdition` narrows it to
	// the shape the page components accept, the same path the real page takes.
	const raw = await readFile(path.join(OUT, chosen.edition), 'utf8');
	// Synthetic pictures are `art://name` in the document; the reader loads
	// http(s) only, so point them at the dev route that serves the generated SVG.
	const detail = JSON.parse(raw.replaceAll('art://', `${url.origin}/workbench/art/`));
	return {
		index,
		chosen,
		edition: toEdition(detail, { timezone: 'UTC' }),
		prefs: null,
		missing: null
	};
};
