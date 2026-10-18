/**
 * Maps what the API returns onto what the page renders. Pure, so the odd cases
 * (a missing alias, a malformed layout) are unit-tested.
 *
 * The detail endpoint carries only title, URL and reasons per item. Everything
 * else the Reader draws (platform, byline, summary, body, image, type) is
 * optional on `EditionItem` and simply absent until the API supplies it.
 */
import type {
	EditionDetailDto,
	EditionItemEntryDto,
	EditionSummaryDto
} from '../api/editions';
import type { BodyBlock, CutCounts, Edition, EditionItem, EditionLink, FrozenLayout, ItemImage, LayoutSection, PageGeometry, Placement, Reason, TypeSpec } from './types';

export const DEFAULT_PAPER_NAME = 'The Daily Tea';
export const DEFAULT_TIMEZONE = 'UTC';

function isRecord(value: unknown): value is Record<string, unknown> {
	return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** `frozen_layout` is user-authored JSON; take only what is well-formed. */
export function layoutFrom(frozen: Record<string, unknown>): FrozenLayout {
	const rawSections = Array.isArray(frozen.sections) ? frozen.sections : [];
	const sections: LayoutSection[] = [];
	for (const raw of rawSections) {
		if (!isRecord(raw) || typeof raw.key !== 'string' || raw.key === '') continue;
		sections.push({
			key: raw.key,
			title: typeof raw.title === 'string' && raw.title !== '' ? raw.title : raw.key,
			span: typeof raw.span === 'number' ? raw.span : 12,
			style: typeof raw.style === 'string' ? raw.style : 'list',
			empty: typeof raw.empty === 'string' ? raw.empty : undefined
		});
	}
	return {
		schema: typeof frozen.schema === 'number' ? frozen.schema : 1,
		name: typeof frozen.name === 'string' ? frozen.name : '',
		sections
	};
}

function reasonsFrom(raw: Record<string, unknown>[]): Reason[] {
	return raw.map((r) => ({
		kind: typeof r.kind === 'string' ? r.kind : '',
		code: typeof r.code === 'string' ? r.code : '',
		params: isRecord(r.params) ? r.params : {}
	}));
}

/**
 * The source's display name. The compose service records which source matched
 * as `matched_feed {alias}`, and `frozen_sources[alias].name` holds its name.
 */
export function sourceNameFor(
	reasons: Reason[],
	frozenSources: Record<string, unknown>
): string {
	const matched = reasons.find((r) => r.code === 'matched_feed');
	const alias = matched?.params.alias;
	if (typeof alias !== 'string') return '';
	const source = frozenSources[alias];
	if (isRecord(source) && typeof source.name === 'string') return source.name;
	return alias;
}

/** `YYYY-MM-DD` of an instant in a timezone (the owner's local date). */
export function localDateOf(iso: string, timeZone: string): string {
	return new Intl.DateTimeFormat('en-CA', { timeZone }).format(new Date(iso));
}

export interface AdaptOptions {
	paperName?: string;
	timezone?: string;
}

function text(value: unknown): string | null {
	return typeof value === 'string' && value.trim() !== '' ? value : null;
}

/**
 * Body blocks arrive as JSON from a plugin, so each one is checked. A block
 * of an unknown kind, or one missing its text, is dropped rather than failing
 * the page (ADR-0010 §1: the set is closed).
 */
export function blocksFrom(raw: unknown): BodyBlock[] | undefined {
	if (!Array.isArray(raw)) return undefined;
	const blocks: BodyBlock[] = [];
	for (const entry of raw) {
		if (!isRecord(entry)) continue;
		const body = text(entry.text);
		switch (entry.kind) {
			case 'paragraph':
			case 'quote':
			case 'code':
				if (body) blocks.push({ kind: entry.kind, text: body });
				break;
			case 'heading': {
				const level = typeof entry.level === 'number' ? Math.round(entry.level) : 2;
				if (body) blocks.push({ kind: 'heading', level: Math.min(6, Math.max(1, level)), text: body });
				break;
			}
			case 'image': {
				const url = text(entry.url);
				if (url) blocks.push({ kind: 'image', url, alt: text(entry.alt) ?? undefined });
				break;
			}
			case 'list': {
				const items = Array.isArray(entry.items)
					? entry.items.map(text).filter((item): item is string => item !== null)
					: [];
				if (items.length > 0) blocks.push({ kind: 'list', ordered: entry.ordered === true, items });
				break;
			}
			default:
				break;
		}
	}
	return blocks.length > 0 ? blocks : undefined;
}

/** `payload.image` is `{url, alt?}`; the page also wants alt text for a placeholder. */
export function imageFrom(raw: unknown, title: string | null): ItemImage | undefined {
	if (!isRecord(raw)) return undefined;
	const url = text(raw.url);
	if (!url) return undefined;
	return { url, alt: text(raw.alt) ?? title ?? 'Photograph' };
}

export function toEdition(detail: EditionDetailDto, options: AdaptOptions = {}): Edition {
	const timezone = options.timezone ?? DEFAULT_TIMEZONE;
	const items: EditionItem[] = detail.items.map((entry) => {
		const reasons = reasonsFrom(entry.reasons);
		return {
			sectionKey: entry.section_key,
			position: entry.position,
			// An older API omits the type; the article renderer is the fallback.
			type: text(entry.type) ?? 'article',
			title: entry.title,
			url: entry.url,
			publishedAt: text(entry.published_at),
			// The API names the source; fall back to resolving it from the snapshot.
			source: text(entry.source) ?? sourceNameFor(reasons, detail.frozen_sources),
			byline: text(entry.author) ?? undefined,
			summary: text(entry.summary) ?? undefined,
			body: blocksFrom(entry.body),
			image: imageFrom(entry.image, entry.title),
			reasons,
			itemVersionId: text(entry.item_version_id) ?? undefined,
			placement: placementFrom(entry)
		};
	});
	return {
		paperName: options.paperName ?? DEFAULT_PAPER_NAME,
		number: detail.number,
		localDate: localDateOf(detail.composed_at, timezone),
		composedAt: detail.composed_at,
		timezone,
		status: detail.status === 'partial' ? 'partial' : 'ready',
		layout: layoutFrom(detail.frozen_layout),
		items,
		pageCount: detail.page_count ?? undefined,
		cuts: cutsFrom(detail),
		geometry: geometryFrom(detail.geometry),
		typeSpec: typeSpecFrom(detail.type_spec)
	};
}

/** One newest-first summary as a reader link (number plus local date). */
export function editionLink(
	summary: EditionSummaryDto,
	timeZone: string = DEFAULT_TIMEZONE
): EditionLink {
	return { number: summary.number, localDate: localDateOf(summary.composed_at, timeZone) };
}

/** The nearest older and newer editions in a (newest-first) summary list. */
export function neighbours(
	summaries: EditionSummaryDto[],
	number: number,
	timeZone: string = DEFAULT_TIMEZONE
): { previous: EditionLink | null; next: EditionLink | null } {
	const link = (s: EditionSummaryDto) => editionLink(s, timeZone);
	const older = summaries.filter((s) => s.number < number).sort((a, b) => b.number - a.number);
	const newer = summaries.filter((s) => s.number > number).sort((a, b) => a.number - b.number);
	return {
		previous: older[0] ? link(older[0]) : null,
		next: newer[0] ? link(newer[0]) : null
	};
}

/**
 * The stored placement, or undefined when the API sent none.
 *
 * A row without a page is not a placement: `page` is what the reader groups by,
 * so an older API that omits the block leaves the edition on the flow layout
 * rather than drawing it at page "".
 */
function placementFrom(entry: EditionItemEntryDto): Placement | undefined {
	const page = text(entry.page);
	if (!page) return undefined;
	return {
		page,
		row: entry.row ?? 0,
		col: entry.col ?? 0,
		colSpan: entry.col_span ?? 1,
		rowSpan: entry.row_span ?? 1,
		lines: entry.lines ?? entry.row_span ?? 1,
		blockKey: entry.block_key ?? null,
		role: entry.role ?? null,
		part: entry.part ?? null,
		parts: entry.parts ?? null,
		blockStart: entry.block_start ?? null,
		blockEnd: entry.block_end ?? null,
		continuesOnPage: entry.continues_on_page ?? null,
		continuedFromPage: entry.continued_from_page ?? null
	};
}

function numberOf(value: unknown): number | undefined {
	return typeof value === 'number' && Number.isFinite(value) ? value : undefined;
}

function geometryFrom(raw: Record<string, unknown> | null | undefined): PageGeometry | undefined {
	if (!raw) return undefined;
	const widthPx = numberOf(raw.width_px);
	const heightPx = numberOf(raw.height_px);
	const contentWidthPx = numberOf(raw.content_width_px);
	const contentHeightPx = numberOf(raw.content_height_px);
	if (widthPx === undefined || heightPx === undefined) return undefined;
	return {
		page: text(raw.page) ?? 'a4',
		columns: numberOf(raw.columns) ?? 12,
		gutterPx: numberOf(raw.gutter_px) ?? 12,
		widthPx,
		heightPx,
		contentWidthPx: contentWidthPx ?? widthPx,
		contentHeightPx: contentHeightPx ?? heightPx
	};
}

function typeSpecFrom(raw: Record<string, unknown> | null | undefined): TypeSpec | undefined {
	if (!raw) return undefined;
	const sizePx = numberOf(raw.size_px);
	const leadingPx = numberOf(raw.leading_px);
	if (sizePx === undefined || leadingPx === undefined) return undefined;
	return {
		family: text(raw.family) ?? 'serif',
		weight: numberOf(raw.weight) ?? 400,
		sizePx,
		leadingPx,
		columnPx: numberOf(raw.column_px) ?? 0
	};
}

/** The cut totals, or undefined when the API sent none and nothing was cut. */
function cutsFrom(detail: EditionDetailDto): CutCounts | undefined {
	const window = detail.cut_window_count ?? 0;
	const seen = detail.cut_seen_count ?? 0;
	// The detail payload sends the two reasons separately and no total.
	const total = window + seen;
	if (total === 0) return undefined;
	return { window, seen, total };
}
