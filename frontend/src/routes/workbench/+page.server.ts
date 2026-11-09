import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { error } from '@sveltejs/kit';
import { toEdition } from '../../lib/layout/adapt';
import type { EditionDetailDto } from '../../lib/api/editions';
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
	family: string;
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

/**
 * One edition cut down to its first sheet, for the contact sheet.
 *
 * A contact sheet is for comparing openings at a glance; the full paper is one
 * click away. Slicing here keeps the comparison honest: the reader draws the same
 * placements it would draw for the real edition, not a hand-made preview.
 */
function firstSheet(detail: EditionDetailDto): EditionDetailDto {
	// A sheet can carry two sections, and the reader keys sheets by page *and*
	// section. Slicing on the page alone would hand it the same page key twice.
	const first = detail.items.find((item) => item.page);
	return {
		...detail,
		items: detail.items.filter(
			(item) => item.page === first?.page && item.section_key === first?.section_key
		),
		page_count: first ? 1 : 0
	} as EditionDetailDto;
}

/**
 * The pages of one edition, in reading order, as the document names them.
 *
 * A sheet is addressed by the composer's own page reference (`A3`, `B12`), not by
 * an index: the workbench exists to check what the composer said, so the address
 * is the composer's.
 */
function pageRefs(detail: EditionDetailDto): string[] {
	const seen: string[] = [];
	for (const item of detail.items) {
		const page = item.page as unknown as string | null;
		if (page && !seen.includes(page)) seen.push(page);
	}
	return seen;
}

function oneSheet(detail: EditionDetailDto, page: string): EditionDetailDto {
	const items = detail.items.filter((item) => (item.page as unknown as string | null) === page);
	return { ...detail, items, page_count: items.length > 0 ? 1 : 0 } as EditionDetailDto;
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
			siblings: [],
			prefs: null,
			missing: 'Run `make workbench` to compose a scenario. Nothing is on disk yet.',
			focus: null,
			compare: null
		};
	}
	const wanted = url.searchParams.get('experiment') ?? index.experiments[0]?.name ?? '';
	const chosen = index.experiments.find((entry) => entry.name === wanted) ?? index.experiments[0];
	if (!chosen) {
		return {
			index,
			chosen: null,
			edition: null,
			siblings: [],
			prefs: null,
			missing: 'No experiments recorded.',
			focus: null,
			compare: null
		};
	}
	// The experiment's own file is untrusted local JSON: `toEdition` narrows it to
	// the shape the page components accept, the same path the real page takes.
	const raw = await readFile(path.join(OUT, chosen.edition), 'utf8');
	// Synthetic pictures are `art://name` in the document; the reader loads
	// http(s) only, so point them at the dev route that serves the generated SVG.
	const detail = JSON.parse(raw.replaceAll('art://', `${url.origin}/workbench/art/`)) as EditionDetailDto;

	// Side by side, page by page: the same consecutive sheets from several
	// treatments, drawn by the reader. Comparing openings alone answers "which
	// looks better"; a run of pages answers "which reads better".
	const compare = url.searchParams.get('compare');
	const sheets = url.searchParams.get('sheets');
	if (compare) {
		const names = compare.split(',').filter(Boolean);
		const wantedPages = (sheets ?? 'A1,A2,A3').split(',').filter(Boolean);
		const columns = [];
		for (const name of names) {
			const entry = index.experiments.find((candidate) => candidate.name === name);
			if (!entry) continue;
			const raw = await readFile(path.join(OUT, entry.edition), 'utf8');
			const detail = JSON.parse(
				raw.replaceAll('art://', `${url.origin}/workbench/art/`)
			) as EditionDetailDto;
			columns.push({
				name,
				label: entry.label,
				sheets: wantedPages.map((page) => ({
					page,
					edition: toEdition(oneSheet(detail, page), { timezone: 'UTC' })
				}))
			});
		}
		return {
			index,
			chosen,
			edition: null,
			siblings: [],
			prefs: null,
			missing: columns.length ? null : 'No treatment in the comparison exists.',
			focus: null,
			compare: { sheets: wantedPages, columns }
		};
	}

	// One sheet at full size: the review surface a 211-pixel thumbnail cannot be.
	// The reader still draws it; this only chooses what to hand it.
	const wantedSheet = url.searchParams.get('sheet');
	if (wantedSheet) {
		const pages = pageRefs(detail);
		const at = pages.indexOf(wantedSheet);
		return {
			index,
			chosen,
			edition: at >= 0 ? toEdition(oneSheet(detail, wantedSheet), { timezone: 'UTC' }) : null,
			siblings: [],
			prefs: null,
			missing: at >= 0 ? null : `This edition has no page ${wantedSheet}.`,
			compare: null,
			focus: {
				sheet: wantedSheet,
				previous: at > 0 ? pages[at - 1] : null,
				next: at >= 0 && at < pages.length - 1 ? pages[at + 1] : null,
				total: pages.length,
				position: at + 1
			}
		};
	}

	// The family's other members, so the same corpus can be compared side by side.
	const siblings: { name: string; label: string; edition: ReturnType<typeof toEdition> }[] = [];
	if (chosen.family) {
		for (const entry of index.experiments.filter(
			(other) => other.family === chosen.family && other.name !== chosen.name
		)) {
			const sibling = await readFile(path.join(OUT, entry.edition), 'utf8');
			const siblingDetail = JSON.parse(
				sibling.replaceAll('art://', `${url.origin}/workbench/art/`)
			) as EditionDetailDto;
			siblings.push({
				name: entry.name,
				label: entry.label,
				edition: toEdition(firstSheet(siblingDetail), { timezone: 'UTC' })
			});
		}
	}
	return {
		index,
		chosen,
		edition: toEdition(detail, { timezone: 'UTC' })
		,
		siblings,
		prefs: null,
		missing: null,
		focus: null,
		compare: null
	};
};
