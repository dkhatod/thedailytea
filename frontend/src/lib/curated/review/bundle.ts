/**
 * The review station's data, as the server hands it over: one bundle per edition,
 * written by `uv run python -m app.curated.probes.review` (DK0375).
 *
 * The bundle is what the engine did, and nothing else. Everything the station shows
 * comes from here: the frames and their page plans, the editorial plan and its
 * reasons, the findings, and the owner's answer key when he has saved one. The
 * station measures nothing and composes nothing. A helper here decides no geometry
 * that the bundle states; it only groups and looks up.
 */
import type { Page, PagePlan, Primitive } from '../page-plan';

/** One frame's grid, in px: the box, the content area and each column's left edge. */
export interface ReviewFrameBox {
	frame_id: string;
	width_px: number;
	height_px: number;
	dpi: number;
	margin_left_px: number;
	margin_right_px: number;
	margin_top_px: number;
	margin_bottom_px: number;
	columns_px: number[];
	gutter_px: number;
	line_px: number;
	content: { x_px: number; y_px: number; w_px: number; h_px: number };
	columns: Array<{ x_px: number; w_px: number }>;
}

/** A structured reason: `{kind, code, params}`, never prose (AGENTS.md). */
export interface ReviewReason {
	kind: string;
	code: string;
	params: Record<string, unknown>;
}

/** A finding, with the page it is pinned to. */
export interface ReviewFinding extends ReviewReason {
	page_n: number;
	/** Who stated it: the page plan's own record, or the critic. */
	source?: 'plan' | 'critic';
	/** The `check.mjs` row the critic ported, e.g. `hole` (critic findings only). */
	rule?: string;
}

/** One frame of an edition: its page plan, or the reason the composer refused. */
export interface ReviewFrame {
	frame: ReviewFrameBox;
	plan: PagePlan | null;
	refusal: string | null;
	findings: ReviewFinding[];
}

/** What the station prints above an item's primitives: a name, not the item's text. */
export interface ReviewItem {
	title: string;
	creator: string;
	kind: string;
	outlet: string | null;
	minutes: number | null;
	unit: string | null;
	has_body: boolean;
}

export interface ReviewFeature {
	item_id: string;
	mode: string;
	weight: number;
	reasons: ReviewReason[];
}

export interface ReviewEditorial {
	edition_id: string;
	date: string;
	label: string;
	lead: string;
	features: ReviewFeature[];
	order: string[];
	pairings: Array<{ feature_id: string; heading_kind: string; item_ids: string[] }>;
	rundown: Array<{ group_id: string; item_ids: string[] }>;
	coming_up: string[];
	counts: { features: number; rundown: number };
	extent: { read: number; watch: number; listen: number };
}

/** The critic's report, or the statement that it judged nothing. */
export interface ReviewCritic {
	status: 'absent' | 'present';
	entry: string;
	note: string;
	badness: number | null;
	by_rule: Record<string, number>;
	by_page: Record<string, number>;
	worst_page: number | null;
	/** One report per frame: the frames are different plans and earn different costs. */
	frames?: Record<
		string,
		{
			pages: number;
			badness: number;
			findings: number;
			by_rule: Record<string, number>;
			worst_page: number | null;
		}
	>;
	/** The findings about the edition rather than one page. */
	findings: Array<ReviewReason & { frame_id: string; rule?: string }>;
}

/** The owner's marked picks for one captured day, when he has saved them. */
export interface ReviewAnswerKey {
	day: string;
	lead?: string | null;
	features: string[];
}

export interface ReviewBundle {
	schema_version: string;
	kind: 'fixture' | 'real';
	edition_id: string;
	label: string;
	date: string;
	inputs: { preset: unknown; favourites: unknown; reader_name: string; facts_version: string };
	reason_text: Record<string, { says: string; control: string }>;
	frames: ReviewFrame[];
	editorial: ReviewEditorial;
	items: Record<string, ReviewItem>;
	badness: number | null;
	findings: Array<ReviewFinding & { frame_id: string }>;
	critic: ReviewCritic;
	answer_key: ReviewAnswerKey | null;
}

export interface ReviewIndexEntry {
	edition_id: string;
	label: string;
	date: string;
	kind: 'fixture' | 'real';
	/** A captured day from a real account: its text is never committed. */
	private: boolean;
	pages: Record<string, number | null>;
	refusal: string | null;
	badness: number | null;
	findings: number;
	critic: string;
}

export interface ReviewIndex {
	schema_version: string;
	/** When the bundles were built, and from which commit: a stale station must say so. */
	built_at?: string;
	git_sha?: string;
	editions: ReviewIndexEntry[];
}

/** When a station's bundles were built, as a person reads it (with the commit beside it). */
export function builtWhen(index: ReviewIndex | null | undefined): string {
	if (!index?.built_at) return 'build time not recorded';
	const at = new Date(index.built_at);
	const stamp = Number.isNaN(at.valueOf())
		? index.built_at
		: `${at.toLocaleDateString([], { day: 'numeric', month: 'short' })} ${at.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`;
	return `${stamp} at ${index.git_sha ?? 'unknown'}`;
}

/**
 * The edition ids the fixture bundles use, and the keys `edition.html` uses for the same
 * editions. The mockup's two presets are `material-*` in the fixtures; its five days are
 * `days-*`. A private day has no reference: the mockup holds only these seven.
 */
const REFERENCE_KEYS: Record<string, string> = {
	'material-morning': 'morning',
	'material-weekend': 'weekend',
	'days-reading': 'reading',
	'days-watching': 'watching',
	'days-quiet': 'quiet',
	'days-heavy': 'heavy',
	'days-nopix': 'nopix'
};

/** The key the reference mockup names this edition by, or null when it has none. */
export function referenceKey(editionId: string): string | null {
	return REFERENCE_KEYS[editionId] ?? null;
}

/**
 * The critic's cost as a person reads it: one decimal. The sum of many float additions is
 * `10976.800000000001`, and a review page that shows that is a page nobody trusts.
 */
export function badness(value: number | null | undefined): string {
	return value === null || value === undefined ? '—' : String(Math.round(value * 10) / 10);
}

/** A page and the second page beside it, or the page alone at the end. */
export type Spread = Page[];

/** The bundle's frame, by id, and the first frame when the id is not there. */
export function frameOf(bundle: ReviewBundle, frameId: string | null): ReviewFrame | undefined {
	return bundle.frames.find((frame) => frame.frame.frame_id === frameId) ?? bundle.frames[0];
}

/** The pages a spread shows: two at a time, as the page kit's reading view does. */
export function spreads(pages: Page[]): Spread[] {
	const out: Spread[] = [];
	for (let index = 0; index < pages.length; index += 2) {
		out.push(pages.slice(index, index + 2));
	}
	return out;
}

/** Every item a page prints, in document order, each once. */
export function itemsOnPage(page: Page): string[] {
	const seen = new Set<string>();
	for (const primitive of page.primitives) {
		if (primitive.item_id) seen.add(primitive.item_id);
	}
	return [...seen];
}

/** A primitive's box, in page pixels, as the plan states it. */
export function primitiveBox(primitive: Primitive): {
	left: string;
	top: string;
	width: string;
	height: string;
} {
	return {
		left: `${primitive.x_px}px`,
		top: `${primitive.y_px}px`,
		width: `${primitive.w_px}px`,
		height: `${primitive.h_px}px`
	};
}

/** A reason's coordinates, when a rule states them: findings may, and today none do. */
export function reasonBox(
	reason: ReviewReason
): { x_px: number; y_px: number; w_px: number; h_px: number } | null {
	const box = reason.params as Record<string, unknown>;
	const keys = ['x_px', 'y_px', 'w_px', 'h_px'];
	if (!keys.every((key) => typeof box[key] === 'number')) return null;
	return {
		x_px: box.x_px as number,
		y_px: box.y_px as number,
		w_px: box.w_px as number,
		h_px: box.h_px as number
	};
}

/** A reason in the paper's own words, its values filled in as the edition prints them. */
export function says(bundle: ReviewBundle, reason: ReviewReason): string {
	const text = bundle.reason_text[reason.code];
	if (!text) return '';
	let sentence = text.says;
	for (const [name, value] of Object.entries(reason.params)) {
		sentence = sentence.split(`{${name}}`).join(String(value));
	}
	return sentence;
}

/** The control a reason is set by, in the paper's words ("your sitting", "your favourites"). */
export function control(bundle: ReviewBundle, reason: ReviewReason): string {
	return bundle.reason_text[reason.code]?.control ?? '';
}

/** An item's place in the edition: a feature with its reasons, or a rundown group. */
export function whyHere(
	bundle: ReviewBundle,
	itemId: string
): { mode: string; weight: number; reasons: ReviewReason[] } | { group: string } | null {
	const feature = bundle.editorial.features.find((entry) => entry.item_id === itemId);
	if (feature) return { mode: feature.mode, weight: feature.weight, reasons: feature.reasons };
	const group = bundle.editorial.rundown.find((entry) => entry.item_ids.includes(itemId));
	if (group) return { group: group.group_id };
	if (bundle.editorial.coming_up.includes(itemId)) return { group: 'coming_up' };
	return null;
}

/** The owner's mark on an item: the lead, one of his picks, or nothing. */
export function answerMark(bundle: ReviewBundle, itemId: string): 'lead' | 'picked' | null {
	if (!bundle.answer_key) return null;
	if (bundle.answer_key.lead === itemId) return 'lead';
	if (bundle.answer_key.features.includes(itemId)) return 'picked';
	return null;
}

/** The findings pinned to one page of one frame. */
export function findingsOnPage(
	bundle: ReviewBundle,
	frameId: string,
	pageN: number
): ReviewFinding[] {
	return bundle.findings.filter(
		(finding) => finding.frame_id === frameId && finding.page_n === pageN
	);
}

/** A page's block list, by group, for the primitive that belongs to it. */
export function blockOf(
	page: Page,
	primitive: Primitive
): { group_id: string; part: number; of_parts: number } | null {
	const groupId = primitive.group_id ?? null;
	if (!groupId) return null;
	const block = (page.blocks ?? []).find((entry) => entry.group_id === groupId);
	if (!block) return { group_id: groupId, part: 1, of_parts: 1 };
	return { group_id: block.group_id, part: block.part, of_parts: block.of_parts };
}
