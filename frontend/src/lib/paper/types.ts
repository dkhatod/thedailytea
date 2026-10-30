/** Response shapes the /home page reads. */
import type { components } from '../api/generated/client';

type Schemas = components['schemas'];

export type Paper = Schemas['PaperOut'];
export type Source = Schemas['SourceOut'];
export type AddSubstackResponse = Schemas['AddSubstackResponse'];

/** `GET /v1/jobs/{id}`: `status` is pending | running | succeeded | failed | dead. */
export type JobStatus = Schemas['JobStatusResponse'];

/*
 * `POST /v1/profiles/{id}/editions` and `GET /v1/profiles/{id}/editions`
 * return untyped JSON (no response model), so openapi.json does not describe
 * them. These mirror `app.schemas.editions`; switch to `Schemas[...]` if those
 * routes gain a `response_model`.
 */

/** `POST /v1/profiles/{id}/editions` → 202 (or 200 when one is already queued). */
export interface GenerateResponse {
	job_id: number;
}

/** One row of `GET /v1/profiles/{id}/editions`, newest first. */
export interface EditionSummary {
	id: string;
	number: number;
	composed_at?: string;
	item_count?: number;
}

/** What the home page renders: the paper, its sources, the compose job and the
 * newest edition. The route `load` composes it; the view reads it. */
export interface PaperOverview {
	paper: Paper | null;
	sources: Source[];
	job: JobStatus | null;
	latest: EditionSummary | null;
	error: string | null;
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
	not_found: 'could not be found',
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
