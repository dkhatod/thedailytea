import { error, json } from '@sveltejs/kit';
import type { RequestHandler } from './$types';
import { readExternalChanges, vaultDir, writeVault } from '../../../lib/studies/notebook/vaultWrite';
import type { VaultNote } from '../../../lib/studies/notebook/vaultWriter';

/**
 * POST /api/vault — writes the given notes into TDT_VAULT_PATH and reports what
 * changed. The destination is configuration, not request data, so a caller
 * cannot aim the writer at an arbitrary directory.
 */
export const POST: RequestHandler = async ({ request }) => {
	const body = (await request.json().catch(() => null)) as { notes?: VaultNote[]; renames?: Record<string, string>; prune?: boolean; force?: string[] } | null;
	if (!body || !Array.isArray(body.notes)) throw error(400, 'Send notes: VaultNote[]');

	const renames = new Map(Object.entries(body.renames ?? {}));
	return json(await writeVault(vaultDir(), body.notes, renames, body.prune !== false, new Set(body.force ?? [])));
};

/** GET /api/vault — notes edited outside the app since we last wrote them. */
export const GET: RequestHandler = async () => json({ changes: await readExternalChanges(vaultDir()) });
