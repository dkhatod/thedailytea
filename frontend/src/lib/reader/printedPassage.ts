export interface PassageTarget {
	versionId: string;
	blockIndex: number;
	startOffset: number;
	endOffset: number;
}

// why: a drop cap's carved initial letter is not one of the primitive's lines · docs/reader.md
export type PrintedLineRange =
	| {
			pageN: number;
			primitiveIndex: number;
			lineIndex: number;
			start: number;
			end: number;
			initial?: never;
	  }
	| {
			pageN: number;
			primitiveIndex: number;
			start: number;
			end: number;
			initial: true;
			lineIndex?: never;
	  };

export interface PrintedPassage {
	status: 'exact';
	pageN: number;
	fragments: PrintedLineRange[];
}

export type PrintedUnavailableReason =
	| 'no-plan'
	| 'version-not-in-edition'
	| 'item-unidentified'
	| 'block-missing'
	| 'unmarkable-block'
	| 'range-outside'
	| 'not-in-frame'
	| 'unverifiable-print';

export type PrintedResolution =
	| PrintedPassage
	| { status: 'unavailable'; reason: PrintedUnavailableReason };

export interface PrintedLineRun {
	text: string;
	marked: boolean;
}

export const PRINTED_PASSAGE_CONTEXT = 'tdt-printed-passage';

interface PlanPrimitive {
	type?: string;
	item_id?: string | null;
	group_id?: string | null;
	initial_text?: string | null;
	lines?: Array<{ text?: string }>;
}

interface PlanPage {
	n: number;
	primitives?: PlanPrimitive[];
}

interface PlanLike {
	pages?: PlanPage[];
	reading_order?: Array<{ page_n: number; index: number }>;
}

interface EditionItemLike {
	itemId?: string | null;
	itemVersionId?: string | null;
}

export function blockText(block: unknown): string | null {
	if (!block || typeof block !== 'object') return null;
	const value = block as Record<string, unknown>;
	if (typeof value.text === 'string') return value.text;
	if (!Array.isArray(value.items)) return null;
	let out = '';
	for (const item of value.items) {
		if (typeof item === 'string') out += item;
		else if (item && typeof item === 'object' && typeof (item as Record<string, unknown>).text === 'string') {
			out += (item as Record<string, unknown>).text as string;
		} else return null;
	}
	return out;
}

function orderedPrimitives(plan: PlanLike, page: PlanPage): PlanPrimitive[] {
	const primitives = page.primitives ?? [];
	const order = plan.reading_order ?? [];
	if (order.length === 0) return primitives;
	const rank = new Map<number, number>();
	for (const ref of order) {
		if (ref.page_n !== page.n) continue;
		rank.set(ref.index, rank.size);
	}
	return primitives
		.map((primitive, index) => ({ primitive, key: rank.get(index) ?? rank.size + index }))
		.sort((a, b) => a.key - b.key)
		.map((entry) => entry.primitive);
}

function unavailable(reason: PrintedUnavailableReason): PrintedResolution {
	return { status: 'unavailable', reason };
}

export function resolvePrintedPassage(
	plan: PlanLike | null,
	editionItems: EditionItemLike[],
	target: PassageTarget,
	sourceBody: unknown[] | undefined
): PrintedResolution {
	if (!plan || !Array.isArray(plan.pages)) return unavailable('no-plan');
	const editionItem = editionItems.find((item) => item.itemVersionId === target.versionId);
	if (!editionItem) return unavailable('version-not-in-edition');
	const itemId = editionItem.itemId;
	if (!itemId) return unavailable('item-unidentified');
	const body = Array.isArray(sourceBody) ? sourceBody : [];
	if (!Number.isInteger(target.blockIndex) || target.blockIndex < 0 || target.blockIndex >= body.length) {
		return unavailable('block-missing');
	}
	const source = blockText(body[target.blockIndex]);
	if (source === null) return unavailable('unmarkable-block');
	if (
		!Number.isInteger(target.startOffset) ||
		!Number.isInteger(target.endOffset) ||
		target.startOffset < 0 ||
		target.endOffset <= target.startOffset ||
		target.endOffset > source.length
	) {
		return unavailable('range-outside');
	}
	const group = `body:${target.blockIndex}`;
	const candidates: Array<{ pageN: number; primitiveIndex: number; primitive: PlanPrimitive }> = [];
	for (const page of plan.pages) {
		if (!page || typeof page.n !== 'number') continue;
		const ordered = orderedPrimitives(plan, page);
		ordered.forEach((primitive, primitiveIndex) => {
			if (primitive.type !== 'text' && primitive.type !== 'rows') return;
			if (primitive.item_id !== itemId || primitive.group_id !== group) return;
			candidates.push({ pageN: page.n, primitiveIndex, primitive });
		});
	}
	if (candidates.length === 0) return unavailable('not-in-frame');

	let reconstructed = '';
	const lineStarts: PrintedLineRange[] = [];
	for (const candidate of candidates) {
		const lines = Array.isArray(candidate.primitive.lines) ? candidate.primitive.lines : [];
		let tight = false;
		const initial =
			typeof candidate.primitive.initial_text === 'string' ? candidate.primitive.initial_text : '';
		if (initial.length > 0) {
			const start = reconstructed.length;
			reconstructed += initial;
			lineStarts.push({
				pageN: candidate.pageN,
				primitiveIndex: candidate.primitiveIndex,
				start,
				end: reconstructed.length,
				initial: true
			});
			tight = true;
		}
		lines.forEach((line, lineIndex) => {
			const text = typeof line?.text === 'string' ? line.text : '';
			if (
				!tight &&
				candidate.primitive.type !== 'rows' &&
				reconstructed.length > 0 &&
				!reconstructed.endsWith('-')
			) {
				reconstructed += ' ';
			}
			tight = false;
			const start = reconstructed.length;
			reconstructed += text;
			lineStarts.push({
				pageN: candidate.pageN,
				primitiveIndex: candidate.primitiveIndex,
				lineIndex,
				start,
				end: reconstructed.length
			});
		});
	}
	if (reconstructed !== source) return unavailable('unverifiable-print');
	const fragments: PrintedLineRange[] = [];
	for (const line of lineStarts) {
		const start = Math.max(target.startOffset, line.start) - line.start;
		const end = Math.min(target.endOffset, line.end) - line.start;
		if (end > start) {
			fragments.push(
				line.initial === true
					? { pageN: line.pageN, primitiveIndex: line.primitiveIndex, start, end, initial: true }
					: {
							pageN: line.pageN,
							primitiveIndex: line.primitiveIndex,
							lineIndex: line.lineIndex,
							start,
							end
						}
			);
		}
	}
	if (fragments.length === 0) return unavailable('range-outside');
	return { status: 'exact', pageN: fragments[0].pageN, fragments };
}

export function highlightLineRuns(
	text: string,
	ranges: PrintedLineRange[] | null | undefined
): PrintedLineRun[] {
	if (!ranges || ranges.length === 0) return [{ text, marked: false }];
	const spans = ranges
		.map((range) => ({ start: Math.max(0, range.start), end: Math.min(text.length, range.end) }))
		.filter((span) => span.end > span.start)
		.sort((a, b) => a.start - b.start || b.end - a.end);
	if (spans.length === 0) return [{ text, marked: false }];
	const runs: PrintedLineRun[] = [];
	let cursor = 0;
	for (const span of spans) {
		if (span.start < cursor) continue;
		if (span.start > cursor) runs.push({ text: text.slice(cursor, span.start), marked: false });
		runs.push({ text: text.slice(span.start, span.end), marked: true });
		cursor = span.end;
	}
	if (cursor < text.length) runs.push({ text: text.slice(cursor), marked: false });
	return runs;
}

/** Whether the highlight covers some of the primitive's carved initial text. */
export function initialIsMarked(
	text: string | null | undefined,
	ranges: PrintedLineRange[] | null | undefined
): boolean {
	if (!text) return false;
	return highlightLineRuns(
		text,
		ranges?.filter((range) => range.initial) ?? null
	).some((run) => run.marked);
}

export function highlightsForPrimitive(
	passage: PrintedPassage | null,
	pageN: number,
	primitiveIndex: number
): PrintedLineRange[] | null {
	if (!passage) return null;
	const ranges = passage.fragments.filter(
		(fragment) => fragment.pageN === pageN && fragment.primitiveIndex === primitiveIndex
	);
	return ranges.length > 0 ? ranges : null;
}
