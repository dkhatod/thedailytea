/**
 * Reading the review bundles off disk, for the development route only (DK0375).
 *
 * `uv run python -m app.curated.probes.review` writes every bundle — the seven fixture
 * editions and, when it is here, each private corpus day — into
 * `harness-local/review/`, with one index naming them all. Nothing is committed: a
 * minimal bundle carries real sources' text.
 *
 * `CURATED_FIXTURE_DIR` points the station at another directory, which is how the
 * station's own Playwright rig reads a bundle it built in a scratch directory.
 */
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import type { ReviewBundle, ReviewIndex } from './bundle';

//: The index the bundle command writes, named so it cannot collide with the scratch
//: plans of other lanes in the same directory (`plan-a4.json`, `recipe-a4.json`).
export const INDEX_NAME = 'review-index.json';

const REPO = path.resolve(process.cwd(), '..');
const DEFAULT_DIR = path.join(REPO, 'harness-local', 'review');

/** The directory the station reads: the generated bundles, or the one named for it. */
export function bundleDir(): string {
	return path.resolve(process.env.CURATED_FIXTURE_DIR ?? DEFAULT_DIR);
}

/** How the station names the directory it read, without printing an absolute path. */
export function bundleSource(): string {
	const dir = bundleDir();
	return dir.startsWith(REPO + path.sep) ? dir.slice(REPO.length + 1) : dir;
}

/** The state the station is in when nothing has been built yet: one command, one path. */
export const EMPTY_HINT = 'uv run python -m app.curated.probes.review';

/** An edition id, never a path: the directory is the station's own. */
export function isEditionId(name: string): boolean {
	return /^[a-z0-9][a-z0-9._-]*$/.test(name);
}

/** The index of editions, or a refusal the caller turns into a 404 with a hint. */
export async function readIndex(): Promise<ReviewIndex> {
	return JSON.parse(await readFile(path.join(bundleDir(), INDEX_NAME), 'utf8')) as ReviewIndex;
}

/** One edition's bundle. The caller has already checked the id. */
export async function readBundle(editionId: string): Promise<ReviewBundle> {
	return JSON.parse(
		await readFile(path.join(bundleDir(), `${editionId}.json`), 'utf8')
	) as ReviewBundle;
}
