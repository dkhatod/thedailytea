/**
 * The owner's verdict on a feature the editor chose (plan §8.0, "No answer key").
 *
 * He reads an edition in the review station and says, one tap per feature, whether he would
 * have featured it: `right-to-feature` or `would-not-have`. The lanes then read
 * `harness-local/review/verdicts.json` and compare the editor's choice with his. The shape is
 * exactly the manager's, so a lane reads it with `jq`:
 *
 *     {"schema_version": "review-verdicts/1",
 *      "verdicts": [{"edition": "days-quiet", "item_id": "d-quiet-q1",
 *                    "verdict": "right-to-feature", "at": "2026-11-15T20:12:04.106Z"}]}
 *
 * One line per feature: tapping again replaces the answer, tapping the answer he chose takes
 * it back (a verdict is his current opinion, not a thread). A temporary file beside the real
 * one and a rename, so a lane never reads half a file. The station is a development route, so
 * the file is written by the dev server and never committed (`harness-local/` is untracked).
 */
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const VERDICTS_SCHEMA = 'review-verdicts/1';

/** The two answers he may give a feature, and nothing else. */
export const VERDICTS = ['right-to-feature', 'would-not-have'] as const;

export type Verdict = (typeof VERDICTS)[number];

export interface FeatureVerdict {
	edition: string;
	item_id: string;
	verdict: Verdict;
	at: string;
}

export interface VerdictBook {
	schema_version: string;
	verdicts: FeatureVerdict[];
}

/** Where the verdicts live: beside the bundles and the notes, one file for the whole review. */
export function verdictsFile(bundleDir: string): string {
	return path.join(bundleDir, 'verdicts.json');
}

/** Every verdict there is. A missing file is an empty book, not an error. */
export async function readVerdicts(bundleDir: string): Promise<VerdictBook> {
	try {
		const document = JSON.parse(await readFile(verdictsFile(bundleDir), 'utf8')) as VerdictBook;
		return {
			schema_version: document.schema_version ?? VERDICTS_SCHEMA,
			verdicts: Array.isArray(document.verdicts) ? document.verdicts.filter(readable) : []
		};
	} catch {
		return { schema_version: VERDICTS_SCHEMA, verdicts: [] };
	}
}

/** One line a hand-edited file may hold, or the line is dropped rather than trusted. */
function readable(entry: unknown): entry is FeatureVerdict {
	if (typeof entry !== 'object' || entry === null) return false;
	const { edition, item_id, verdict, at } = entry as Record<string, unknown>;
	return (
		typeof edition === 'string' &&
		typeof item_id === 'string' &&
		typeof at === 'string' &&
		VERDICTS.includes(verdict as Verdict)
	);
}

/** The verdicts for one edition, by feature, for the page that draws them. */
export function verdictsFor(book: VerdictBook, editionId: string): Record<string, FeatureVerdict> {
	const out: Record<string, FeatureVerdict> = {};
	for (const verdict of book.verdicts) {
		if (verdict.edition === editionId) out[verdict.item_id] = verdict;
	}
	return out;
}

/** How many features of an edition have a verdict, for the index. */
export function verdictCount(book: VerdictBook, editionId: string): number {
	return book.verdicts.filter((verdict) => verdict.edition === editionId).length;
}

/**
 * Save one verdict: replace this feature's line, and write the whole file atomically.
 *
 * A `null` verdict *removes* the line: that is how he takes back a tap he did not mean. The
 * saved line carries `at`, the moment he tapped, so a lane can tell two rounds apart.
 */
export async function saveVerdict(
	bundleDir: string,
	{ edition, item_id, verdict }: { edition: string; item_id: string; verdict: Verdict | null }
): Promise<FeatureVerdict | null> {
	const book = await readVerdicts(bundleDir);
	const rest = book.verdicts.filter(
		(existing) => !(existing.edition === edition && existing.item_id === item_id)
	);
	const saved: FeatureVerdict | null =
		verdict === null
			? null
			: { edition, item_id, verdict, at: new Date().toISOString() };
	const sorted = [...rest, ...(saved ? [saved] : [])].sort(
		(a, b) => a.edition.localeCompare(b.edition) || a.item_id.localeCompare(b.item_id)
	);
	const file = verdictsFile(bundleDir);
	await mkdir(path.dirname(file), { recursive: true });
	const temporary = `${file}.${process.pid}.tmp`;
	await writeFile(temporary, `${JSON.stringify({ ...book, verdicts: sorted }, null, 2)}\n`);
	await rename(temporary, file);
	return saved;
}

/** Whether the route may save this body: a real edition, a real feature, one of two answers. */
export function validVerdict(
	body: unknown
): body is { edition: string; item_id: string; verdict: Verdict | null } {
	if (typeof body !== 'object' || body === null) return false;
	const { edition, item_id, verdict } = body as Record<string, unknown>;
	if (typeof edition !== 'string' || !/^[a-z0-9][a-z0-9._-]*$/.test(edition)) return false;
	if (typeof item_id !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9._-]*$/.test(item_id)) return false;
	return verdict === null || VERDICTS.includes(verdict as Verdict);
}
