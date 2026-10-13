/** Response shapes the /home page reads. */
import type { components } from '../api/generated/client';

type Schemas = components['schemas'];

export type Paper = Schemas['PaperOut'];
export type Source = Schemas['SourceOut'];
export type AddSubstackResponse = Schemas['AddSubstackResponse'];

/*
 * TASK-DK0003 owns the job and edition endpoints. Until they are in
 * openapi.json, these mirror the contract in its tests
 * (backend/tests/test_edition_api.py on feat/compose-edition). Replace them
 * with `Schemas[...]` once that PR merges and the client is regenerated.
 */

/** `POST /v1/profiles/{id}/editions` → 202 (or 200 when one is already queued). */
export interface GenerateResponse {
	job_id: number | string;
}

/** `GET /v1/jobs/{id}`. */
export interface JobStatus {
	status: 'pending' | 'running' | 'succeeded' | 'failed' | 'dead';
	error: string | null;
}

/** One row of `GET /v1/profiles/{id}/editions`, newest first. */
export interface EditionSummary {
	id: string;
	number: number;
	composed_at?: string;
	item_count?: number;
}

/** The list endpoint may return a bare array or a cursor page `{items}`. */
export function editionRows(body: unknown): EditionSummary[] {
	if (Array.isArray(body)) return body as EditionSummary[];
	if (body && typeof body === 'object' && Array.isArray((body as { items?: unknown }).items)) {
		return (body as { items: EditionSummary[] }).items;
	}
	return [];
}

const SOURCE_ERRORS: Record<string, string> = {
	timeout: 'timed out',
	unreachable: 'could not be reached',
	parse_error: 'did not return a readable feed',
	auth_required: 'needs a login',
	rate_limited: 'asked us to slow down',
	plugin_crash: 'failed unexpectedly',
	schema_violation: 'is misconfigured'
};

/** A typed fetch failure (docs/plugins.md §6) in plain words. */
export function sourceErrorText(code: string | null | undefined): string {
	return (code && SOURCE_ERRORS[code]) || 'is unavailable';
}
