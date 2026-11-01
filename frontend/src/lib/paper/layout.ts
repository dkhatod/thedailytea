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
	types?: string[];
};

export type BlockSelection = Feed & { media?: string };

export type Block = {
	key: string;
	max?: number;
	allow_archive?: boolean;
	style?: string;
	selection?: BlockSelection;
	[key: string]: unknown;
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
	[key: string]: unknown;
};

/** A section's page budget may be a count or "as needed". */
export const DYNAMIC = 'dynamic';

/** The look-back values the settings surface offers (design §9). */
export const WINDOWS: { value: string; label: string }[] = [
	{ value: '24h', label: '24 hours' },
	{ value: '3d', label: '3 days' },
	{ value: '7d', label: '7 days' }
];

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

		const pages = text(data, `sections.${index}.pages`);
		if (pages === DYNAMIC) {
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

		// Sources, channels and kinds by name. A channel is a tag under the hood,
		// but the reader picks it from the paper's own names and never types raw
		// tag syntax (TASK-DK0102).
		const aliases = data.getAll(`sections.${index}.sources`).map(String).filter(Boolean);
		const channels = data.getAll(`sections.${index}.channels`).map(String).filter(Boolean);
		const types = data.getAll(`sections.${index}.types`).map(String).filter(Boolean);
		const feed: Feed = { ...(section.feed ?? {}) };
		delete feed.aliases;
		if (aliases.length) feed.aliases = aliases;
		// A section's tags are its channels. The page sends the names it offered,
		// so a tag the page did not show (a hand-written layout) survives, while a
		// channel the reader unchecked is gone.
		const offered = offeredChannels(text(data, `sections.${index}.channel_choices`));
		const kept = (section.feed?.tags ?? []).filter(
			(tag) => !offered.has(tag.trim().toLowerCase())
		);
		delete feed.tags;
		const nextTags = [...kept, ...channels];
		if (nextTags.length) feed.tags = nextTags;
		delete feed.types;
		if (types.length) feed.types = types;
		section.feed = feed;

		section.blocks = readBlocks(section, data, index);
		sections.push(section);
	}

	// Only the last section may grow with its content.
	sections.forEach((section, at) => {
		if (at < sections.length - 1 && section.pages === DYNAMIC) section.pages = 1;
	});

	return { ok: true, layout: { ...stored, sections } };
}

/** The channel names the page offered for a section, case-folded. */
function offeredChannels(raw: string | null): Set<string> {
	if (!raw) return new Set();
	try {
		const parsed: unknown = JSON.parse(raw);
		if (!Array.isArray(parsed)) return new Set();
		return new Set(
			parsed.filter((one): one is string => typeof one === 'string').map((one) => one.trim().toLowerCase())
		);
	} catch {
		return new Set();
	}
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
		const max = int(data, `${prefix}.max`);
		if (max !== null) block.max = max;
		block.allow_archive = data.get(`${prefix}.allow_archive`) !== null;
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
