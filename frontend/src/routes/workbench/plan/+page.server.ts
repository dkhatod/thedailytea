import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { error } from '@sveltejs/kit';
import { editionFromPlan, PlanRefusal } from '../../../lib/layout/fromPlan';
import type { EditionPageData } from '../../../lib/layout/types';
import type { PageServerLoad } from './$types';

/**
 * An intent **plan** in the product's own reader (TASK-DK0310, dev only).
 *
 * The composition workbench composes in Python and writes experiment documents; this route
 * reads the *new* engine's plan — `intent.surface_plan` — and hands it to the same reader the
 * product renders. Nothing here composes, fetches or writes: no `editions` row, no API call, no
 * network. The file is untrusted local JSON and `editionFromPlan` narrows it, refusing by name
 * when a page states no grid rather than drawing a page with invented columns.
 *
 * Why it exists: the new engine's paper could only be looked at in the slice surface, which is a
 * study harness. Reaching it through the production reader is what makes "does it read better?"
 * a question you can answer by looking.
 */

const OUT = path.resolve(process.cwd(), '..', 'harness-local', 'slice', 'out');
/** Plans for a snapshot the slice has not built: `harness-local/plan-reader/<snapshot>-<shape>.json`. */
const EXTRA = path.resolve(process.cwd(), '..', 'harness-local', 'plan-reader');

/** The snapshots on disk that carry a plan, and the shapes each one has. */
async function inventory(): Promise<{ snapshot: string; shapes: string[] }[]> {
	try {
		// Pinned reader fixtures can exist without mutable slice artifacts.
		const names = await readdir(OUT).catch(() => [] as string[]);
		const found = new Map<string, Set<string>>();
		for (const name of names) {
			const files = await readdir(path.join(OUT, name)).catch(() => [] as string[]);
			const shapes = files
				.filter((file) => /^plan-(a4|phone)\.json$/.test(file))
				.map((file) => file.slice('plan-'.length, -'.json'.length));
			if (shapes.length) found.set(name, new Set(shapes));
		}
		// The reader's own export, for a snapshot the slice never built (`directory`).
		for (const file of await readdir(EXTRA).catch(() => [] as string[])) {
			const match = /^(.+)-(a4|phone)\.json$/.exec(file);
			if (!match) continue;
			const [, snapshot, shape] = match;
			const shapes = found.get(snapshot) ?? new Set<string>();
			shapes.add(shape);
			found.set(snapshot, shapes);
		}
		return [...found]
			.map(([snapshot, shapes]) => ({ snapshot, shapes: [...shapes].sort() }))
			.sort((a, b) => a.snapshot.localeCompare(b.snapshot));
	} catch {
		return [];
	}
}

export const load: PageServerLoad = async ({ url }) => {
	if (!import.meta.env.DEV) error(404, 'Not found');
	const snapshots = await inventory();
	if (snapshots.length === 0) {
		return {
			snapshots: [],
			chosen: null,
			shape: null,
			data: null,
			notes: null,
			missing: 'No plan is on disk. The plans are written by the composition report (`make slice`).'
		};
	}
	const snapshot = url.searchParams.get('snapshot') ?? snapshots[0].snapshot;
	const entry = snapshots.find((row) => row.snapshot === snapshot) ?? snapshots[0];
	const shape = url.searchParams.get('shape') ?? entry.shapes[0] ?? 'a4';
	const file = path.join(OUT, entry.snapshot, `plan-${shape}.json`);

	let raw: string;
	try {
		raw = await readFile(file, 'utf8');
	} catch {
		try {
			raw = await readFile(path.join(EXTRA, `${entry.snapshot}-${shape}.json`), 'utf8');
		} catch {
			return {
				snapshots,
				chosen: entry.snapshot,
				shape,
				data: null,
				notes: null,
				missing: `No plan for ${entry.snapshot} ${shape}. The report writes them; this route reads them.`
			};
		}
	}

	try {
		const { edition, notes } = editionFromPlan(JSON.parse(raw));
		const data: EditionPageData = {
			slug: `plan-${entry.snapshot}-${shape}`,
			edition,
			previous: null,
			next: null,
			editions: [{ number: edition.number, localDate: edition.localDate }],
			hasMore: false
		};
		return { snapshots, chosen: entry.snapshot, shape, data, notes, missing: null };
	} catch (failure) {
		// The refusal is the answer: a plan whose pages disagree with the reader's model must not
		// draw, and the page says which field it could not find.
		if (failure instanceof PlanRefusal) {
			return {
				snapshots,
				chosen: entry.snapshot,
				shape,
				data: null,
				notes: null,
				missing: failure.message
			};
		}
		throw failure;
	}
};
