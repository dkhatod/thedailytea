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
	open_at?: 'reader' | 'source';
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
	/** The item's one typed view (ADR-0039 §4); `facetsFrom` validates it. */
	facets?: Record<string, unknown> | null;
	/** The version a mark in the margin is anchored to (ADR-0014). */
	item_version_id?: string | null;
	/** The item itself; keeping the whole article attaches by this id. */
	item_id?: string | null;
	/** Where the composer put this row (ADR-0013). Absent before schema 3. */
	page?: string | null;
	row?: number | null;
	col?: number | null;
	col_span?: number | null;
	row_span?: number | null;
	lines?: number | null;
	block_key?: string | null;
	role?: string | null;
	part?: number | null;
	parts?: number | null;
	block_start?: number | null;
	block_end?: number | null;
	continues_on_page?: string | null;
	continued_from_page?: string | null;
	/** What a bounded reading unit prints (docs/page-contract.md). */
	display?: Record<string, unknown> | null;
	/**
	 * A sample the preview's sketch composed, not a stored story (ADR-0047 §4).
	 * It carries no body: the pane draws placeholder type in the measured rows.
	 */
	sketch?: boolean;
}

/** A section that printed nothing, from `GET /v1/editions/{id}`. */
export interface QuietSectionDto {
	section_key: string;
	title: string;
	empty: string;
}

/** A quiet section's printed line, from `GET /v1/editions/{id}` (ADR-0047). */
export interface EditionNoteDto {
	section_key: string;
	title: string;
	text: string;
	page: string;
	row: number;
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
	/** Sections the layout had that printed nothing (`title` + the sentence). */
	quiet_sections?: QuietSectionDto[];
	/** The same sections as a line each, with the page and row they print on. */
	notes?: EditionNoteDto[];
	/** The frozen page grid (ADR-0013). Absent on editions before schema 3. */
	page_count?: number | null;
	/**
	 * The rows the plan reserved for the index line, from the stored plan's index sheet
	 * (`plan.pages[].index.rows`, `TASK-DK0351`). `null` when the plan states none, and
	 * absent on an older API: the sheet then counts the rows itself.
	 */
	plan_index_rows?: number | null;
	/** The reader's clearing generations when this detail was read (slice D fence). */
	read_generation?: number;
	paper_generation?: number;
	geometry?: Record<string, unknown> | null;
	type_spec?: Record<string, unknown> | null;
	composer_version?: string | null;
}
