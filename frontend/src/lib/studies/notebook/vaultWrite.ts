import { mkdir, readdir, readFile, rename, unlink, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { rewriteLinks, vaultFilename, vaultPlan, type VaultNote } from './vaultWriter';

export interface VaultResult {
	created: string[];
	written: string[];
	skipped: string[];
	removed: string[];
}

/** Files the app wrote carry this identity; anything else in the folder is yours. */
const OWNED_ID = /^id:\s*(\S+)\s*$/m;

async function ownedFiles(dir: string): Promise<Map<string, string[]>> {
	const owned = new Map<string, string[]>();
	for (const file of await readdir(dir)) {
		if (!file.endsWith('.md')) continue;
		let text = '';
		try {
			text = await readFile(join(dir, file), 'utf8');
		} catch {
			continue;
		}
		const frontmatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(text);
		const id = frontmatter ? OWNED_ID.exec(frontmatter[1])?.[1] : undefined;
		if (id) owned.set(id, [...(owned.get(id) ?? []), file]);
	}
	return owned;
}

/**
 * Where the vault lives. The client never chooses this: a browser-supplied
 * directory would let any request write anywhere on the host.
 */
export function vaultDir(fallback = '../harness-local/vault'): string {
	return process.env.TDT_VAULT_PATH?.trim() || fallback;
}

/**
 * Writes the notes into the vault, one file per note, named after its title.
 * Each file is written to a temporary name and renamed into place, so a reader
 * (or a sync daemon) never sees a half-written note.
 */
export async function writeVault(
	dir: string,
	notes: VaultNote[],
	renames = new Map<string, string>(),
	/** A one-note save must not sweep the rest of the vault away. */
	prune = true
): Promise<VaultResult> {
	await mkdir(dir, { recursive: true });

	const existing: Record<string, string> = {};
	for (const note of notes) {
		const name = vaultFilename(note);
		try {
			existing[name] = await readFile(join(dir, name), 'utf8');
		} catch {
			// Absent is the normal case for a new note.
		}
	}

	const plan = vaultPlan(notes, existing);
	const result: VaultResult = { created: [], written: [], skipped: [], removed: [] };
	for (const write of plan) {
		if (write.action === 'skip') {
			result.skipped.push(write.path);
			continue;
		}
		const target = join(dir, write.path);
		await mkdir(dirname(target), { recursive: true });
		const temporary = `${target}.tmp`;
		await writeFile(temporary, rewriteLinks(write.content, renames), 'utf8');
		await rename(temporary, target);
		(write.action === 'create' ? result.created : result.written).push(write.path);
	}
	// A note that was deleted, or renamed onto a new filename, leaves its old file
	// behind. Only files carrying our own identity are removed, never yours.
	const expected = new Map(plan.map((write) => [write.id, write.path]));
	for (const [id, files] of await ownedFiles(dir)) {
		for (const file of files) {
			if (expected.get(id) === file) continue;
			// A note in this batch at a different path is a stale duplicate from a
			// rename, so it always goes. Anything else only goes on a full sweep.
			if (!expected.has(id) && !prune) continue;
			await unlink(join(dir, file));
			result.removed.push(file);
		}
	}
	return result;
}

/** One note back out of the vault, for round-trip checks. */
export async function readVaultNote(dir: string, note: VaultNote): Promise<string | undefined> {
	try {
		return await readFile(join(dir, vaultFilename(note)), 'utf8');
	} catch {
		return undefined;
	}
}
