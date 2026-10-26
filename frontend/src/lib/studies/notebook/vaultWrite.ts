import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';
import { rewriteLinks, vaultFilename, vaultPlan, type VaultNote } from './vaultWriter';

export interface VaultResult {
	created: string[];
	written: string[];
	skipped: string[];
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
export async function writeVault(dir: string, notes: VaultNote[], renames = new Map<string, string>()): Promise<VaultResult> {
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
	const result: VaultResult = { created: [], written: [], skipped: [] };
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
