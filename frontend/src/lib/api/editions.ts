/**
 * Response shapes of the edition routes (backend/app/schemas/editions.py).
 *
 * TEMPORARY: the routes return a raw `JSONResponse`, so `openapi.json` carries
 * no response schema for them and the generated client cannot type these.
 * They mirror the Pydantic models field for field. When the routes declare a
 * `response_model`, delete this file and use `components['schemas'][...]`.
 */

export interface EditionSummaryDto {
	id: string;
	number: number;
	composed_at: string;
	status: string;
	item_count: number;
	cut_window_count: number;
	cut_seen_count: number;
	cut_count: number;
}

/** `GET /v1/profiles/{id}/editions`: newest first, cursor-paginated. */
export interface EditionListDto {
	items: EditionSummaryDto[];
	next_cursor: string | null;
}

export interface EditionItemEntryDto {
	section_key: string;
	position: number;
	title: string | null;
	url: string | null;
	reasons: Record<string, unknown>[];
	/** Added by ADR-0010; absent on an older API. */
	type?: string | null;
	published_at?: string | null;
	source?: string | null;
	summary?: string | null;
	/** `payload.body`: typed blocks, validated by `blocksFrom`. */
	body?: Record<string, unknown>[] | null;
	author?: string | null;
	/** `payload.image`: `{url, alt?}`. */
	image?: Record<string, unknown> | null;
}

/** `GET /v1/editions/{id}`. */
export interface EditionDetailDto {
	id: string;
	profile_id: string;
	number: number;
	composed_at: string;
	status: string;
	frozen_layout: Record<string, unknown>;
	frozen_sources: Record<string, unknown>;
	cut_window_count: number;
	cut_seen_count: number;
	items: EditionItemEntryDto[];
}
