/**
 * What the source list says about each source, in plain words.
 *
 * Pure, so the wording is unit-tested. Health comes from the API
 * (`unknown | ok | degraded | failed`, docs/plugins.md §6); the error is a
 * typed code, never prose.
 */
import type { Source, StarterSource } from './types';

export type SourceKind = 'substack' | 'feed';

export function statusLabel(source: Pick<Source, 'health' | 'last_run_status'>): string {
	if (source.health === 'ok') return 'OK';
	if (source.health === 'degraded') return 'Retrying';
	if (source.health === 'failed') return 'Failing';
	return 'Not fetched';
}

/** A typed failure in a sentence, and what the reader can do about it. */
const ERRORS: Record<string, { text: string; retries: boolean }> = {
	timeout: { text: 'Timed out.', retries: true },
	unreachable: { text: 'Could not be reached.', retries: true },
	rate_limited: { text: 'Asked us to slow down.', retries: true },
	plugin_crash: { text: 'Failed unexpectedly.', retries: true },
	not_found: {
		text: 'Address not found. Check it in Settings.',
		retries: false
	},
	parse_error: {
		text: 'Did not return a readable feed. Check the address in Settings.',
		retries: false
	},
	auth_required: { text: 'Needs a login. Add it in Settings.', retries: false },
	schema_violation: {
		text: 'Its settings are not valid. Check them in Settings.',
		retries: false
	}
};

const RETRY = 'It will be tried again before your next edition.';

/** The "Last error" line, or null when the source is fine or has no error. */
export function errorNote(
	source: Pick<Source, 'health' | 'last_run_status' | 'last_run_error'>
): string | null {
	if (source.health === 'ok' || source.last_run_status !== 'failed') return null;
	const known = source.last_run_error ? ERRORS[source.last_run_error] : undefined;
	const text = known?.text ?? 'Could not be fetched.';
	return known?.retries && source.health === 'degraded' ? `${text} ${RETRY}` : text;
}

/** "Never" for a source that has not worked yet, otherwise the formatted time. */
export function lastSuccessText(iso: string | null | undefined, format: (d: Date) => string) {
	return iso ? format(new Date(iso)) : 'Never';
}

/** The host a feed lives on, for the line under a source's name. */
export function feedHost(url: string | null | undefined): string {
	if (!url) return '';
	try {
		return new URL(url).host;
	} catch {
		return '';
	}
}

/** The catalog entry the user typed, by name or alias, ignoring case. */
export function findStarter(catalog: StarterSource[], typed: string): StarterSource | undefined {
	const wanted = typed.trim().toLowerCase();
	if (!wanted) return undefined;
	return catalog.find(
		(entry) => entry.name.toLowerCase() === wanted || entry.alias.toLowerCase() === wanted
	);
}

/** What the add, fetch-now and remove actions answer with (`lib/server/sourceActions.ts`). */
export type SourceFormResult =
	| { action: 'addSource'; message: string; from: SourceKind; source: string }
	| { action: 'addSource'; added: string; created: boolean }
	| { action: 'fetchNow'; id: string; message: string }
	| { action: 'fetchNow'; id: string; finished: boolean }
	| { action: 'removeSource'; id: string; message: string }
	| { action: 'removeSource'; removed: string };

/** A page's whole form result, which may also hold another action's answer. */
export type ActionResultLike = { action?: unknown; [key: string]: unknown };

const SOURCE_ACTIONS = ['addSource', 'fetchNow', 'removeSource'];

/** The part of a page's form result that is about sources, or null. */
export function asSourceResult(form: ActionResultLike | null | undefined): SourceFormResult | null {
	return form && typeof form.action === 'string' && SOURCE_ACTIONS.includes(form.action)
		? (form as SourceFormResult)
		: null;
}
