/**
 * The owner's notes on a page, and the one file they live in (DK0375).
 *
 * He reads a page and writes what he thinks of it; the lanes then read
 * `harness-local/review/notes.json`. One note per page: saving again replaces the text,
 * because a note is his current opinion of that page, not a thread. The shape is small on
 * purpose, so a lane can read it with `jq`:
 *
 *     {"schema_version": "review-notes/1",
 *      "notes": [{"edition_id": "days-heavy", "page_n": 3, "text": "...", "saved_at": "..."}]}
 *
 * The station is a development route, so the file is written by the dev server and never
 * committed (`harness-local/` is untracked).
 */
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';

export const NOTES_SCHEMA = 'review-notes/1';

export interface PageNote {
	edition_id: string;
	page_n: number;
	text: string;
	saved_at: string;
}

export interface Notebook {
	schema_version: string;
	notes: PageNote[];
}

/** Where the notes live: beside the bundles, so one directory holds the whole review. */
export function notesFile(bundleDir: string): string {
	return path.join(bundleDir, 'notes.json');
}

/** Every note there is. A missing file is an empty notebook, not an error. */
export async function readNotes(bundleDir: string): Promise<Notebook> {
	try {
		const document = JSON.parse(await readFile(notesFile(bundleDir), 'utf8')) as Notebook;
		return {
			schema_version: document.schema_version ?? NOTES_SCHEMA,
			notes: Array.isArray(document.notes) ? document.notes : []
		};
	} catch {
		return { schema_version: NOTES_SCHEMA, notes: [] };
	}
}

/** The notes for one edition, by page, for the page that draws them. */
export function notesFor(notebook: Notebook, editionId: string): Record<number, PageNote> {
	const out: Record<number, PageNote> = {};
	for (const note of notebook.notes) {
		if (note.edition_id === editionId) out[note.page_n] = note;
	}
	return out;
}

/** How many notes an edition has, for the index. */
export function noteCount(notebook: Notebook, editionId: string): number {
	return notebook.notes.filter((note) => note.edition_id === editionId).length;
}

/**
 * Save one note: replace this page's note, and write the whole file atomically.
 *
 * An empty text *removes* the note: that is how the owner clears one he no longer means.
 * A temporary file beside it and a rename, so a reader never sees half a notebook.
 */
export async function saveNote(
	bundleDir: string,
	{ edition_id, page_n, text }: { edition_id: string; page_n: number; text: string }
): Promise<PageNote | null> {
	const notebook = await readNotes(bundleDir);
	const rest = notebook.notes.filter(
		(existing) => !(existing.edition_id === edition_id && existing.page_n === page_n)
	);
	const cleared = text.trim() === '';
	const note: PageNote = {
		edition_id,
		page_n,
		text: text.trim(),
		saved_at: new Date().toISOString()
	};
	const sorted = [...rest, ...(cleared ? [] : [note])].sort(
		(a, b) => a.edition_id.localeCompare(b.edition_id) || a.page_n - b.page_n
	);
	const file = notesFile(bundleDir);
	await mkdir(path.dirname(file), { recursive: true });
	const temporary = `${file}.${process.pid}.tmp`;
	await writeFile(temporary, `${JSON.stringify({ ...notebook, notes: sorted }, null, 2)}\n`);
	await rename(temporary, file);
	return cleared ? null : note;
}

/** Whether an edition's note on a page may be saved: a real edition, a real page number. */
export function validNote(body: unknown): body is {
	edition_id: string;
	page_n: number;
	text: string;
} {
	if (typeof body !== 'object' || body === null) return false;
	const { edition_id, page_n, text } = body as Record<string, unknown>;
	return (
		typeof edition_id === 'string' &&
		/^[a-z0-9][a-z0-9._-]*$/.test(edition_id) &&
		typeof page_n === 'number' &&
		Number.isInteger(page_n) &&
		page_n >= 1 &&
		typeof text === 'string' &&
		text.length <= 4000
	);
}
