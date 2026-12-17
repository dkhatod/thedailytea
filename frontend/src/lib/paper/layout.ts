/**
 * The layout the reader edits, and the one form shape that saves it
 * (ADR-0038; TASK-DK0098).
 *
 * The page renders the stored layout. The form submits *only the controls the
 * reader has* — title, page budget, sources, kinds, look-back, and a block's
 * order, maximum and archive choice — named by their position in the visual
 * order. The server action merges those values into the stored layout, so a
 * control this slice does not offer (a rank, a cap, a block role) is carried
 * through untouched instead of silently dropped.
 *
 * One rule the reader must not have to know: only the last section may grow
 * with its content. Appending a section therefore gives the section that was
 * last a fixed budget.
 */
export type Feed = {
	aliases?: string[];
	tags?: string[];
	/** Legacy: a saved layout may still carry it, and it is ignored. */
	types?: string[];
};

export type BlockSelection = Feed & { media?: string };

export type Block = {
	key: string;
	max?: number;
	allow_archive?: boolean;
	style?: string;
	/** The reader's look: "auto" or a name from the catalogue (design §2). */
	look?: string;
	/** The reader's width: "auto", "narrow", "half", "wide" or "full". */
	width?: string;
	/**
	 * The reader's size: a share of the page for a list ("quarter", "half",
	 * "page"), or absent for "as much as it needs" (ADR-0044). A story ignores
	 * it, because a story ends where its text ends.
	 */
	height?: string;
	/**
	 * A contents block's targets: the section keys it points at, in the order it
	 * tries them, and the item tags it keeps (ADR-0045). Both are refused on
	 * every other look, because a block has one selection rule.
	 */
	from?: string[];
	tags?: string[];
	selection?: BlockSelection;
	/**
	 * What the composer would print this block as when the layout names no look,
	 * width or height (ADR-0076). The server sends it beside the layout and
	 * `composition/block_defaults.py` is its one author, so the surface shows the
	 * composer's answer instead of a table of its own. It is a *default*, never a
	 * stored choice: it is stripped before a draft is saved, because writing it
	 * back would freeze today's answer into every saved paper.
	 *
	 * The answer is always an object. A `null` look is an answer too: the block's
	 * own definition does not decide it, so the day's items do, and a settings
	 * response has not seen them (Q63, Q65). `because` then names the rule that
	 * declined. The `null` form of this key is only a payload from before the
	 * answer had a reason in it; the surface reads it as a decline.
	 */
	resolved?: ResolvedBlock | null;
	/**
	 * What a person set, and `null` for each key they left to the paper (Q70).
	 *
	 * A choice is not an outcome: the composer reads a block's role first, so a
	 * tile chosen for a lead prints as a story. The two facts travel separately
	 * and the surface never lets one stand for the other. Read, never written.
	 */
	chosen?: ChosenBlock | null;
	[key: string]: unknown;
};

/**
 * What a silent block prints at, and why (ADR-0076; Q65, Q70, Q71, Q74, Q75).
 *
 * The shape is the API's, not this file's: it is generated from `openapi.json`, so
 * a field the server adds, renames or removes is a type error here rather than
 * `undefined` on a reader's screen.
 *
 * `look`, `width` and `height` are `null` together when the server declines — the
 * day's items decide, and a settings response has not seen them — and `decided_by`
 * says so as the repo's structured reason (`{kind, code, params}`): `kind: "paper"`
 * is the decline, `code` names the rule, and `params` carries its evidence (the role
 * that decided, or the one kind a selection pins). `because` is the composer's own
 * word for an adjustment it made (`role`, `too_narrow`), and `adjusted_from` is the
 * look the reader asked for, set exactly when it moved it. Read, never written.
 */
export type BlockReason = {
	kind: 'block' | 'composer' | 'paper';
	code: string;
	params: Record<string, unknown>;
};

export type ResolvedBlock = {
	look: string | null;
	width: string | null;
	height: string | null;
	decided_by: BlockReason;
	because: string | null;
	adjusted_from?: string | null;
};

/**
 * What a person set on a block, and nothing else (Q70).
 *
 * It is a separate fact from `resolved` on purpose: `style: "lead"` with
 * `look: "tile"` stores the tile and prints a story, so the panel says both in
 * words. A key the person left alone is `null`, never the value the composer will
 * use. Read, never written.
 */
export type ChosenBlock = {
	look: string | null;
	width: string | null;
	height: string | null;
};

export type Section = {
	key: string;
	title: string;
	pages?: number | 'dynamic';
	feed?: Feed;
	window?: string;
	rank?: string;
	cap?: number;
	empty?: string;
	repeat?: boolean;
	blocks?: Block[];
	[key: string]: unknown;
};

export type Layout = {
	schema: number;
	name: string;
	sections: Section[];
	/** What a full section does with the stories it cannot fit (ADR-0047).
	 *  Absent means `strict`: a paper saved before the choice keeps its shape. */
	overflow?: 'strict' | 'continue';
	[key: string]: unknown;
};

/** A section's page budget may be a count or "as needed". */
export const DYNAMIC = 'dynamic';

/**
 * The order a section's stories are chosen in (docs/composition.md §3). The
 * backend registry (`app/rankers`) is the source of truth and
 * `rank.parity.test.ts` fails when these names drift from it. Every ranker
 * writes its own reason code, so the reader sees the order in "Why here?".
 */
export const RANK_CHOICES: { value: string; label: string; hint: string }[] = [
	{ value: 'newest_first', label: 'Newest first', hint: 'What arrived last leads.' },
	{ value: 'soonest_first', label: 'Starting soonest', hint: 'An upcoming event comes before a later one.' },
	{ value: 'source_priority', label: 'Source order', hint: 'A source you rate higher comes first.' }
];

export const DEFAULT_RANK = 'newest_first';

/** The look-back values the settings surface offers (design §9). */
export const WINDOWS: { value: string; label: string }[] = [
	{ value: '24h', label: '24 hours' },
	{ value: '3d', label: '3 days' },
	{ value: '7d', label: '7 days' }
];

/**
 * The look menu: every name the composer prints, with the one line the reader
 * reads beside it (design §5, §12). The backend table is the source of truth and
 * `looks.parity.test.ts` fails when these names drift from it.
 */
export const LOOK_CHOICES: { value: string; label: string; hint: string }[] = [
	{ value: 'auto', label: 'Automatic', hint: 'The composer picks what the type suits.' },
	{ value: 'story', label: 'Story', hint: 'A headline, a deck and running text.' },
	{ value: 'brief', label: 'Brief', hint: 'Short items stacked under one heading.' },
	{ value: 'line', label: 'Headlines', hint: 'One line each, like an index.' },
	{ value: 'row', label: 'List with pictures', hint: 'A line and a small picture each.' },
	{ value: 'tile', label: 'Covers', hint: 'A grid of pictures with captions.' },
	{ value: 'agenda', label: 'Calendar', hint: 'Grouped by day, with a date header.' },
	{
		value: 'contents',
		label: 'Contents',
		hint: 'One headline each, with the page the story prints on.'
	}
];

/** The one look whose entries come from other sections (ADR-0045). */
export const CONTENTS_LOOK = 'contents';

/**
 * The width menu: Automatic, then the four named steps (design §2). `span` is
 * the number of the page's twelve columns the step fills, so a menu can draw the
 * choice instead of naming it.
 */
export const WIDTH_CHOICES: { value: string; label: string; hint: string; span?: number }[] = [
	{ value: 'auto', label: 'Automatic', hint: 'The composer chooses the width.' },
	{ value: 'narrow', label: 'Narrow', hint: 'Four columns: a rail beside a story.', span: 4 },
	{ value: 'half', label: 'Half', hint: 'Six columns: half the page.', span: 6 },
	{ value: 'wide', label: 'Wide', hint: 'Eight columns, with a rail beside it.', span: 8 },
	{ value: 'full', label: 'Full', hint: 'The whole width of the page.', span: 12 }
];

/**
 * The size menu: a share of the page, offered on the looks that list whole
 * entries (ADR-0044). Absent is "as much as it needs".
 */
export const HEIGHT_CHOICES: { value: string; label: string; hint: string; share?: number }[] = [
	{ value: 'auto', label: 'As needed', hint: 'The entries decide how tall the block is.' },
	{
		value: 'quarter',
		label: 'A quarter',
		hint: 'A short rail: a few entries, then it stops.',
		share: 0.25
	},
	{ value: 'half', label: 'Half', hint: 'Half the page, filled with whole entries.', share: 0.5 },
	{ value: 'page', label: 'Whole page', hint: 'The block may use the whole page.', share: 1 }
];

/** The looks whose entries are atomic, so a size can stop them (ADR-0044/0045). */
/**
 * The page a paper prints on: the size name, and four margins in millimetres.
 *
 * The names and the printable band are the composer's, not this file's:
 * `PAGE_SIZES_MM`, `MARGIN_MIN_MM` and `MARGIN_MAX_MM` in
 * `backend/app/composition/sheet.py`, and the defaults are the ones `Margins`
 * carries. The API refuses a page outside them when the paper is saved, so these
 * are the same bound restated — not a second opinion.
 */
export const MARGIN_MIN_MM = 10;
export const MARGIN_MAX_MM = 40;

export type PageMargins = { top: number; right: number; bottom: number; left: number };

export type PageSettings = { page: string; margin_mm: PageMargins };

export type PageChoice = {
	value: string;
	label: string;
	/** The sheet in millimetres, so the surface can draw its true shape. */
	width: number;
	height: number;
	hint: string;
};

export const PAGE_CHOICES: PageChoice[] = [
	{ value: 'a4', label: 'A4', width: 210, height: 297, hint: 'The taller sheet' },
	{ value: 'letter', label: 'US Letter', width: 216, height: 279, hint: 'The shorter sheet' }
];

/** The four edges, in the order they print around the page. */
export const PAGE_EDGES: { key: keyof PageMargins; label: string }[] = [
	{ key: 'top', label: 'Head' },
	{ key: 'right', label: 'Right' },
	{ key: 'bottom', label: 'Foot' },
	{ key: 'left', label: 'Left' }
];

export const DEFAULT_MARGINS: PageMargins = { top: 18, right: 16, bottom: 10, left: 16 };

/** The page as it is stored, with the composer's defaults filled in. */
export function pageOf(layout: Layout): PageSettings {
	const type = (layout.type ?? {}) as Record<string, unknown>;
	const stored = (type.margin_mm ?? {}) as Partial<PageMargins>;
	const fallback = PAGE_CHOICES[0]!.value;
	return {
		page: typeof type.page === 'string' ? type.page : fallback,
		margin_mm: {
			top: typeof stored.top === 'number' ? stored.top : DEFAULT_MARGINS.top,
			right: typeof stored.right === 'number' ? stored.right : DEFAULT_MARGINS.right,
			bottom: typeof stored.bottom === 'number' ? stored.bottom : DEFAULT_MARGINS.bottom,
			left: typeof stored.left === 'number' ? stored.left : DEFAULT_MARGINS.left
		}
	};
}

/**
 * Drop the keys a save must not carry, so a draft is exactly what a save
 * writes (ADR-0046, ADR-0076).
 *
 * `feed.types` is gone from the model: the validator refuses the key, a save
 * already drops it, and the composer ignores it. A paper saved before that change
 * still carries it, so anything that sends a layout — the preview most of all —
 * has to strip it first. Otherwise the compose is refused for a key nobody reads
 * and the pane says only "unavailable".
 *
 * `resolved` is the look, width and height the server says a silent block prints
 * at. It is an answer, not a setting: sending it back would store a default as
 * though the reader had chosen it.
 */
export function composable(layout: Layout): Layout {
	return {
		...layout,
		sections: layout.sections.map((section) => {
			const clean: Section = { ...section };
			delete clean.types;
			// A `feed` that was there stays, even when empty: "no source named" is a
			// rule the paper keeps, and dropping the key would rewrite the shape.
			if (section.feed) {
				const feed: Feed = { ...section.feed };
				delete feed.types;
				clean.feed = feed;
			}
			if (section.blocks) {
				clean.blocks = section.blocks.map((block) => {
					const next: Block = { ...block };
					// A server-sent answer is not part of the layout (ADR-0076): a save
					// writes only what a person chose, so neither fact travels back.
					delete next.resolved;
					delete next.chosen;
					if (!block.selection) return next;
					const selection: BlockSelection = { ...block.selection };
					delete selection.types;
					return { ...next, selection };
				});
			}
			return clean;
		})
	};
}

export const SIZED_LOOKS = new Set(['line', 'row', 'agenda', 'tile', 'contents']);

const LOOK_VALUES = new Set(LOOK_CHOICES.map((choice) => choice.value));
const HEIGHT_VALUES = new Set(HEIGHT_CHOICES.map((choice) => choice.value));
const WIDTH_VALUES = new Set(WIDTH_CHOICES.map((choice) => choice.value));

/**
 * The item kinds the paper prints today, offered by name. A kind already in a
 * saved feed is always shown too, so an older or plugin-specific value is never
 * silently dropped by the form.
 */
export const KINDS: { value: string; label: string }[] = [
	{ value: 'article', label: 'Articles' },
	{ value: 'video', label: 'Videos' },
	{ value: 'audio', label: 'Audio' },
	{ value: 'event', label: 'Events' }
];

/**
 * The item kinds as tag words, for the field a reader types in.
 *
 * ADR-0046 removed the kind *filter* from the model and kept the kinds as a
 * vocabulary: a source is seeded with the kind its plugin emits, and a section
 * routes by that word like any other tag. This list is the suggestion, not a
 * constraint — a reader may type anything.
 */
export const ITEM_KINDS = KINDS.map((kind) => kind.value);

/** Read a form field that may be absent. */
function text(data: FormData, name: string): string | null {
	const value = data.get(name);
	return typeof value === 'string' ? value : null;
}

function int(data: FormData, name: string): number | null {
	const value = text(data, name);
	if (value === null || !/^\d+$/.test(value)) return null;
	return Number(value);
}

/** The submitted indexes of one prefix, e.g. `sections.3.` → 3. */
function indexes(data: FormData, prefix: string, suffix: string): number[] {
	const found = new Set<number>();
	const pattern = new RegExp(`^${prefix}(\\d+)\\.${suffix}$`);
	for (const name of data.keys()) {
		const match = pattern.exec(name);
		if (match) found.add(Number(match[1]));
	}
	return [...found].sort((a, b) => a - b);
}

/**
 * Tags from one field, the same rule the source card uses: commas separate,
 * space is trimmed, and a repeat that differs only in case is dropped. The
 * first spelling wins, so the reader keeps the word they typed.
 */
export function splitTags(raw: unknown): string[] {
	if (typeof raw !== 'string') return [];
	const out: string[] = [];
	const seen = new Set<string>();
	for (const part of raw.split(',')) {
		const tag = part.trim().replace(/\s+/g, ' ');
		if (!tag) continue;
		const key = tag.toLowerCase();
		if (seen.has(key)) continue;
		seen.add(key);
		out.push(tag);
	}
	return out;
}

export type Parsed =
	| { ok: true; layout: Layout }
	| { ok: false; message: string };

export class LayoutFormError extends Error {}

/**
 * Merge a settings form into the stored layout.
 *
 * `presets` supplies the shape of a new section, so the frontend never
 * hardcodes one: the backend owns what a section looks like.
 */
export function applyLayoutForm(stored: Layout, presets: Record<string, Layout>, data: FormData): Parsed {
	const templateSource = presets.front_page?.sections?.at(-1);
	if (!templateSource) {
		return { ok: false, message: 'The paper preset is not available. Reload the page.' };
	}

	const order = indexes(data, 'sections.', 'key');
	if (order.length === 0) {
		return { ok: false, message: 'A paper needs at least one section.' };
	}
	if (order.some((index, at) => index !== at)) {
		return { ok: false, message: 'The form was not sent from this page. Reload it and try again.' };
	}

	const sections: Section[] = [];
	const seen = new Set<string>();
	for (const index of order) {
		const key = text(data, `sections.${index}.key`);
		if (!key) {
			return { ok: false, message: 'The form was not sent from this page. Reload it and try again.' };
		}
		if (seen.has(key)) {
			return { ok: false, message: 'Two sections share the same key. Reload the page and try again.' };
		}
		seen.add(key);

		const base = stored.sections.find((section) => section.key === key);
		const section: Section = base
			? { ...base }
			: { ...structuredClone(templateSource), key, title: 'New section' };

		const title = text(data, `sections.${index}.title`);
		if (title === null || !title.trim()) {
			return { ok: false, message: 'Every section needs a title.' };
		}
		section.title = title.trim();

		// An empty box means "as long as it needs", the same as the sentinel below;
		// a section that is no longer last is given a fixed budget further down.
		const pages = (text(data, `sections.${index}.pages`) ?? '').trim();
		if (pages === '' || pages === DYNAMIC) {
			section.pages = DYNAMIC;
		} else {
			const count = int(data, `sections.${index}.pages`);
			if (count === null || count < 1 || count > 24) {
				return {
					ok: false,
					message: `"${section.title}": the page budget must be 1 to 24, or "As needed".`
				};
			}
			section.pages = count;
		}

		const window = text(data, `sections.${index}.window`);
		if (window) section.window = window;
		// Order and the quiet line were author-only until TASK-DK0177. A field the
		// form does not send keeps the stored value, so an old form still saves.
		const rank = text(data, `sections.${index}.rank`);
		if (rank !== null && RANK_CHOICES.some((choice) => choice.value === rank)) section.rank = rank;
		const empty = text(data, `sections.${index}.empty`);
		if (empty !== null) {
			// An emptied box means "say nothing", which is the composer's default.
			if (empty.trim()) section.empty = empty.trim();
			else delete section.empty;
		}

		// Sources by name; tags as one field, comma-separated.
		const aliases = data.getAll(`sections.${index}.sources`).map(String).filter(Boolean);
		// A field that is absent (an older form) keeps the stored tags; a field
		// that is present as an empty string means the reader cleared them.
		const tagsField = `sections.${index}.tags`;
		const tags = data.has(tagsField) ? splitTags(data.get(tagsField)) : (section.feed?.tags ?? []);
		const feed: Feed = { ...(section.feed ?? {}) };
		delete feed.aliases;
		if (aliases.length) feed.aliases = aliases;
		delete feed.tags;
		if (tags.length) feed.tags = tags;
		// Kinds are gone from the model: a stored key is dropped, never sent,
		// because the layout validator refuses an unknown key.
		delete feed.types;
		section.feed = feed;

		section.blocks = readBlocks(section, data, index);
		sections.push(section);
	}

	// Only the last section may grow with its content.
	sections.forEach((section, at) => {
		if (at < sections.length - 1 && section.pages === DYNAMIC) section.pages = 1;
	});

	const page = readPage(stored, data);
	if (!page.ok) return { ok: false, message: page.message };

	// A form that carries no `overflow` leaves the stored choice alone: an older
	// page must not silently reset a setting it does not show (ADR-0047).
	const sent = data.get('overflow');
	const overflow: 'strict' | 'continue' | undefined =
		sent === null ? stored.overflow : sent === 'continue' ? 'continue' : 'strict';

	// `composable` also clears a legacy `types` a block's selection still carries,
	// which the parse above does not visit.
	const layout: Layout = { ...stored, sections, type: page.type as Record<string, unknown> };
	if (overflow !== undefined) layout.overflow = overflow;
	return { ok: true, layout: composable(layout) };
}

/**
 * The page fields, merged into the stored type spec.
 *
 * A field the form does not carry keeps the stored page: the surface hosts the
 * same form as a page and as a dialog, and an older form must not reset a paper's
 * page. A value the composer cannot print is refused here, before the save, so
 * the reader reads one sentence instead of a refusal from the API.
 */
function readPage(
	stored: Layout,
	data: FormData
): { ok: true; type: Record<string, unknown> } | { ok: false; message: string } {
	const type = { ...((stored.type ?? {}) as Record<string, unknown>) };
	const storedPage = pageOf(stored);

	// A form that carries no page at all leaves the stored one exactly as it is:
	// saving through a surface without these controls must not materialise the
	// defaults into a sparse layout.
	const carried = ['type.page', ...PAGE_EDGES.map(({ key }) => `type.margin_mm.${key}`)];
	if (!carried.some((name) => data.has(name))) return { ok: true, type };

	const chosen = text(data, 'type.page') ?? storedPage.page;
	if (!PAGE_CHOICES.some((choice) => choice.value === chosen)) {
		return { ok: false, message: 'Page: choose A4 or US Letter.' };
	}

	const margins = { ...storedPage.margin_mm };
	for (const { key } of PAGE_EDGES) {
		const raw = text(data, `type.margin_mm.${key}`);
		if (raw === null) continue;
		const value = Number(raw.trim());
		if (
			!raw.trim() ||
			!Number.isInteger(value) ||
			value < MARGIN_MIN_MM ||
			value > MARGIN_MAX_MM
		) {
			return {
				ok: false,
				message: `Page: the ${key} margin must be ${MARGIN_MIN_MM} to ${MARGIN_MAX_MM} mm.`
			};
		}
		margins[key] = value;
	}

	return { ok: true, type: { ...type, page: chosen, margin_mm: margins } };
}

/** The value a surface posts for "the paper decides" (ADR-0076, Q57). */
export const DERIVED = 'derived';

/**
 * One of a block's three geometry keys, from what the form posted.
 *
 * Three answers, because silence and a choice are different statements:
 *
 * - a known value is the reader's choice, and is stored as one;
 * - `DERIVED` is "no choice", so the key is removed and the composer's default
 *   applies — never written down, because a stored default freezes today's
 *   answer into the paper;
 * - an absent field leaves the stored key alone, so a form that does not show
 *   the control (an older page, a surface without geometry) saves the rest of
 *   the block whole.
 */
function setGeometry(
	block: Block,
	data: FormData,
	name: string,
	field: 'look' | 'width' | 'height',
	known: Set<string>
): void {
	const posted = text(data, name);
	if (posted === DERIVED) delete block[field];
	else if (posted !== null && known.has(posted)) block[field] = posted;
}

/** A section's blocks, in the submitted order, merged by key. */
function readBlocks(section: Section, data: FormData, index: number): Block[] | undefined {
	const order = indexes(data, `sections.${index}.blocks.`, 'key');
	if (order.length === 0) return section.blocks;

	const blocks: Block[] = [];
	for (const at of order) {
		const prefix = `sections.${index}.blocks.${at}`;
		const key = text(data, `${prefix}.key`);
		if (!key) throw new LayoutFormError('a block lost its key');
		const base = section.blocks?.find((block) => block.key === key);
		const block: Block = base ? { ...base } : { key };
		// The server's answers are read from the layout, never written back into it
		// (ADR-0076): a saved paper holds what a person chose and nothing else.
		delete block.resolved;
		delete block.chosen;
		const max = int(data, `${prefix}.max`);
		if (max !== null) block.max = max;
		// A field the form does not show keeps the stored value. A field it shows
		// posts a choice or `DERIVED`, which clears the key so the composer's own
		// answer applies (ADR-0076).
		setGeometry(block, data, `${prefix}.look`, 'look', LOOK_VALUES);
		setGeometry(block, data, `${prefix}.width`, 'width', WIDTH_VALUES);
		setGeometry(block, data, `${prefix}.height`, 'height', HEIGHT_VALUES);
		// The archive box is not offered on a contents block, and the save
		// path refuses the flag there: a pointer holds no items to fill (ADR-0059).
		if (block.look === CONTENTS_LOOK) delete block.allow_archive;
		else block.allow_archive = data.get(`${prefix}.allow_archive`) !== null;
		// A contents block names its targets (ADR-0045). Both keys are cleared on
		// another look: the save path refuses them there, and the form must not
		// carry a stale target across a look change.
		if (block.look === CONTENTS_LOOK) {
			const from = data.getAll(`${prefix}.from`).map(String).filter(Boolean);
			if (from.length) block.from = from;
			else delete block.from;
			// The tags a contents line keeps, written the way a section's tags
			// are. An absent field (an older form) keeps the stored ones; an
			// empty string means the reader cleared them.
			const tagsField = `${prefix}.tags`;
			const tags = data.has(tagsField) ? splitTags(data.get(tagsField)) : (block.tags ?? []);
			if (tags.length) block.tags = tags;
			else delete block.tags;
		} else {
			delete block.from;
			delete block.tags;
		}
		blocks.push(block);
	}
	return blocks;
}

/**
 * One sentence naming the field the API refused, and why (no codes reach the
 * reader). `sections[1].blocks[2].max` reads as "Section 2, block 3: Most
 * items must be a whole number in range."
 */
export function describeLayoutFault(fault: { field: string; code: string }): string {
	const reason = REASONS[fault.code] ?? 'is not valid.';
	const where = LOCATION.exec(fault.field);
	if (!where) return `${fault.field}: ${reason}`;
	const [, section, block, leaf] = where;
	const place = `Section ${Number(section) + 1}${block === undefined ? '' : `, block ${Number(block) + 1}`}`;
	const name = leaf ? (LEAF[leaf] ?? leaf) : '';
	return `${place}${name ? `: ${name}` : ''} ${reason}`;
}

const LOCATION = /^sections\[(\d+)\](?:\.blocks\[(\d+)\])?(?:\.(\w+))?$/;

const LEAF: Record<string, string> = {
	title: 'Title',
	pages: 'Pages',
	window: 'Look back',
	rank: 'Order',
	cap: 'Most items',
	empty: 'Empty text',
	blocks: 'Blocks',
	feed: 'Sources',
	key: 'Key',
	max: 'Most items',
	style: 'Look',
	'allow_archive': 'Allow older stories',
	height: 'Size',
	'from': 'Takes stories from',
	tags: 'Only these tags',
	selection: 'Selection',
	media: 'Media'
};

const REASONS: Record<string, string> = {
	unknown_key: 'has a setting this paper does not know. Reload the page and try again.',
	type: 'has the wrong kind of value.',
	required: 'is required.',
	out_of_range: 'must be a whole number in range.',
	bad_value: 'is not one of the available choices.',
	duplicate_key: 'is used twice. Reload the page and try again.',
	not_last: 'may only be "As needed" on the last section.'
};

/**
 * Every block that prints one source, and how it got there (design §12).
 *
 * A block that names the source's alias is a pin: the reader can change that
 * block's look from the source card. A block that routes by a tag the source
 * carries is not this source's to edit, so it is shown as a note only.
 */
export type Appearance = {
	sectionIndex: number;
	section: string;
	blockIndex: number;
	blockKey: string;
	blockLabel: string;
	look: string;
	because: 'alias' | 'tag';
};

export function appearancesOf(
	layout: Layout,
	source: { alias: string; channels?: string[] }
): Appearance[] {
	const tags = new Set((source.channels ?? []).map((tag) => tag.toLowerCase()));
	const found: Appearance[] = [];
	layout.sections.forEach((section, sectionIndex) => {
		(section.blocks ?? []).forEach((block, blockIndex) => {
			const selection = block.selection ?? section.feed ?? {};
			const aliases = block.selection?.aliases ?? section.feed?.aliases ?? [];
			const blockTags = block.selection?.tags ?? section.feed?.tags ?? [];
			const byAlias = aliases.includes(source.alias);
			const byTag = !byAlias && blockTags.some((tag) => tags.has(tag.toLowerCase()));
			if (!byAlias && !byTag) return;
			found.push({
				sectionIndex,
				section: section.title,
				blockIndex,
				blockKey: block.key,
				blockLabel: block.style ? capitalise(block.style) : 'Main',
				// The default the composer resolved, then the reader's own look: a
				// block that names none prints as the page decides, not as "auto"
				// (ADR-0076).
				look: block.resolved?.look ?? block.look ?? 'auto',
				because: byAlias ? 'alias' : 'tag'
			});
		});
	});
	return found;
}

/** One block's look, set or cleared. The layout is returned whole, to save. */
export function setBlockLook(
	layout: Layout,
	sectionIndex: number,
	blockKey: string,
	look: string
): Parsed {
	if (!LOOK_VALUES.has(look)) return { ok: false, message: 'That look is not one this paper prints.' };
	const section = layout.sections[sectionIndex];
	if (!section) return { ok: false, message: 'That block is gone. Reload the page.' };
	const blocks = section.blocks ?? [];
	const at = blocks.findIndex((block) => block.key === blockKey);
	if (at === -1) return { ok: false, message: 'That block is gone. Reload the page.' };
	const next = blocks.slice();
	next[at] = { ...blocks[at], look };
	// The look is the one change; `composable` drops what a save must not carry,
	// including the server's `resolved` defaults (ADR-0076), because this layout is
	// posted back whole.
	return {
		ok: true,
		layout: composable({
			...layout,
			sections: layout.sections.map((one, index) =>
				index === sectionIndex ? { ...one, blocks: next } : one
			)
		})
	};
}

function capitalise(value: string): string {
	return value.charAt(0).toUpperCase() + value.slice(1);
}
