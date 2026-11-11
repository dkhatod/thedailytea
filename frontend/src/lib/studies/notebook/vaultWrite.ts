import { mkdir, readdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import {
	contentHash,
	decideWrites,
	emptyIndex,
	rewriteLinks,
	vaultFilename,
	type VaultIndex,
	type VaultNote
} from './vaultWriter';

export interface VaultResult {
	created: string[];
	written: string[];
	skipped: string[];
	removed: string[];
	/** Conflict copies taken away because you resolved the note. */
	resolved: string[];
	/** Incoming versions that could not overwrite a file edited elsewhere. */
	conflicts: { id: string; title: string; path: string; conflictPath: string }[];
}

/** The record of what we last wrote. Beside the notes, not inside them. */
export const INDEX_FILE = '.tdt-vault.json';

/** A file carrying our identity, unless it is a conflict copy we must keep. */
const CONFLICT_FILE = / \(conflict [^)]+\)\.md$/;

/**
 * Where the vault lives. The client never chooses this: a browser-supplied
 * directory would let any request write anywhere on the host.
 */
export function vaultDir(fallback = '../harness-local/vault'): string {
	return process.env.TDT_VAULT_PATH?.trim() || fallback;
}

async function readIndex(dir: string): Promise<VaultIndex> {
	try {
		const parsed = JSON.parse(await readFile(join(dir, INDEX_FILE), 'utf8')) as VaultIndex;
		if (parsed?.version === 1 && parsed.files) return { ...parsed, conflicts: parsed.conflicts ?? {} };
	} catch {
		// No index yet: every owned file is adopted by its frontmatter id.
	}
	return emptyIndex();
}

async function writeIndex(dir: string, index: VaultIndex): Promise<void> {
	await writeFile(join(dir, INDEX_FILE), JSON.stringify(index, null, '\t'), 'utf8');
}

/** Everything on disk, so an outside edit is visible before we touch anything. */
async function readMarkdown(dir: string): Promise<Record<string, string>> {
	const files: Record<string, string> = {};
	for (const file of await readdir(dir)) {
		if (!file.endsWith('.md')) continue;
		try {
			files[file] = await readFile(join(dir, file), 'utf8');
		} catch {
			// A file that vanished mid-scan is simply not a candidate.
		}
	}
	return files;
}

async function ownedFiles(dir: string): Promise<Map<string, string[]>> {
	const owned = new Map<string, string[]>();
	for (const [file, text] of Object.entries(await readMarkdown(dir))) {
		if (CONFLICT_FILE.test(file)) continue;
		const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text);
		const id = frontmatter ? /^id:\s*(\S+)\s*$/m.exec(frontmatter[1])?.[1] : undefined;
		if (id) owned.set(id, [...(owned.get(id) ?? []), file]);
	}
	return owned;
}

function stamp(date = new Date()): string {
	return date.toISOString().slice(0, 16).replace(/[:T]/g, '-');
}

/**
 * Writes the notes into the vault, one file per note, named after its title.
 * Each file is written to a temporary name and renamed into place, so nothing
 * ever reads a half-written note.
 *
 * If a file changed outside the app since we wrote it, the incoming version
 * goes to a conflict copy and the outside edit is left alone. Losing your
 * writing is worse than having two files to compare.
 */
export async function writeVault(dir: string, notes: VaultNote[], renames = new Map<string, string>(), prune = true, force = new Set<string>()): Promise<VaultResult> {
	await mkdir(dir, { recursive: true });

	const [index, existing] = await Promise.all([readIndex(dir), readMarkdown(dir)]);
	const decisions = decideWrites(notes, existing, index, stamp(), force);
	const result: VaultResult = { created: [], written: [], skipped: [], removed: [], resolved: [], conflicts: [] };

	for (const decision of decisions) {
		const content = rewriteLinks(decision.content, renames);

		if (decision.action === 'skip') {
			result.skipped.push(decision.path);
			index.files[decision.path] = { id: decision.id, hash: contentHash(existing[decision.path]) };
			continue;
		}
		if (decision.action === 'conflict' && decision.conflictPath) {
			await writeFile(join(dir, decision.conflictPath), content, 'utf8');
			index.conflicts[decision.conflictPath] = { id: decision.id };
			result.conflicts.push({ id: decision.id, title: decision.title, path: decision.path, conflictPath: decision.conflictPath });
			continue;
		}

		const target = join(dir, decision.path);
		await mkdir(dirname(target), { recursive: true });
		const temporary = `${target}.tmp`;
		await writeFile(temporary, content, 'utf8');
		await rename(temporary, target);
		index.files[decision.path] = { id: decision.id, hash: contentHash(content) };
		(decision.action === 'create' ? result.created : result.written).push(decision.path);
	}

	// A note that was deleted, or renamed onto a new filename, leaves its old file
	// behind. Only files carrying our own identity are removed, never yours.
	const expected = new Map(decisions.map((decision) => [decision.id, decision.path]));
	for (const [id, files] of await ownedFiles(dir)) {
		for (const file of files) {
			if (expected.get(id) === file) continue;
			// A note in this batch at a different path is a stale duplicate from a
			// rename, so it always goes. Anything else only goes on a full sweep.
			if (!expected.has(id) && !prune) continue;
			await unlink(join(dir, file));
			delete index.files[file];
			result.removed.push(file);
		}
	}

	// Resolving a note (an intentional overwrite) removes its conflict copies, so
	// nothing is left behind to confuse you later.
	for (const [file, entry] of Object.entries(index.conflicts)) {
		if (!force.has(entry.id)) continue;
		await unlink(join(dir, file)).catch(() => {});
		delete index.conflicts[file];
		result.resolved.push(file);
	}

	await writeIndex(dir, index);
	return result;
}

export interface ExternalChange {
	id: string;
	title: string;
	path: string;
	content: string;
}

/**
 * Files edited outside the app: on disk but not matching what we last wrote.
 * This is what a two-way review is built on.
 */
export async function readExternalChanges(dir: string): Promise<ExternalChange[]> {
	const [index, files] = await Promise.all([readIndex(dir), readMarkdown(dir)]);
	const changes: ExternalChange[] = [];
	for (const [file, content] of Object.entries(files)) {
		if (CONFLICT_FILE.test(file)) continue;
		const recorded = index.files[file];
		if (!recorded) continue;
		if (contentHash(content) === recorded.hash) continue;
		changes.push({ id: recorded.id, title: file.replace(/\.md$/, ''), path: file, content });
	}
	return changes;
}

/** One note back out of the vault, for round-trip checks. */
export async function readVaultNote(dir: string, note: VaultNote): Promise<string | undefined> {
	try {
		return await readFile(join(dir, vaultFilename(note)), 'utf8');
	} catch {
		return undefined;
	}
}
