/**
 * What a section will print, in one sentence (TASK-DK0106).
 *
 * The settings surface used to name the schema: "Look back", "Allow older
 * stories", "Kinds". A reader had to know the composer to guess the outcome.
 * These functions state the outcome instead, from the draft and the counts the
 * page already has — no extra read, no second query.
 *
 * Pure, so the sentences are unit-tested without a page.
 */
import { DYNAMIC, KINDS, WINDOWS, type Block, type Section } from './layout';

export interface Reach {
	/** Sources this section selects today. */
	sources: number;
}

/** The window named the way a reader says it: "the last 7 days". */
export function describeWindow(window: string | undefined): string {
	const known = WINDOWS.find((one) => one.value === (window ?? '7d'));
	return `the last ${known?.label ?? '7 days'}`;
}

/** The kinds named as a list, or "every kind" when nothing is ticked. */
export function describeKinds(section: Section): string {
	const chosen = section.feed?.types ?? [];
	if (chosen.length === 0) return 'every kind';
	const labels = chosen.map(
		(kind) => KINDS.find((one) => one.value === kind)?.label.toLowerCase() ?? kind
	);
	return list(labels);
}

/** Whether the section takes every source, and how many that is. */
export function describeSources(section: Section, reach: Reach): string {
	const pinned = section.feed?.aliases?.length ?? 0;
	const tags = section.feed?.tags ?? [];
	if (tags.length) {
		const named = list(tags.map((tag) => `“${tag}”`));
		return pinned ? `sources tagged ${named}, plus ${pinned} pinned` : `sources tagged ${named}`;
	}
	if (pinned) return pinned === 1 ? '1 pinned source' : `${pinned} pinned sources`;
	if (reach.sources === 1) return '1 source';
	if (reach.sources === 0) return 'no source yet';
	return `all ${reach.sources} sources`;
}

/** A section's page budget, stated as length. */
export function describePages(section: Section): string {
	if (section.pages === DYNAMIC) return 'as long as its items need';
	return `up to ${section.pages ?? 1} ${(section.pages ?? 1) === 1 ? 'page' : 'pages'}`;
}

/**
 * One sentence for the section header: what it takes, from when, and how long
 * it may run. This is the sentence a reader should be able to check without
 * opening a single control.
 */
export function summarizeSection(section: Section, reach: Reach): string {
	return `Prints ${describeSources(section, reach)} from ${describeWindow(
		section.window
	)}: ${describeKinds(section)}. ${capital(
		describePages(section)
	)}${blocksOf(section).length ? `, in ${blockCount(section)}` : ''}.`;
}

/** "2 blocks", or "1 block". */
export function blockCount(section: Section): string {
	const count = blocksOf(section).length;
	return `${count} ${count === 1 ? 'block' : 'blocks'}`;
}

/** A block's name in the reader's words: "Lead story", not "lead". */
export function blockTitle(block: Block): string {
	// A contents block is named by what it does, not by its role: it has none
	// (ADR-0045 §1).
	if (block.look === 'contents') return 'Contents';
	const style = (block.style ?? 'story').toLowerCase();
	if (style === 'lead') return 'Lead story';
	if (style === 'brief') return 'Brief';
	return 'Story';
}

/** What a block prints, in one line: look, width and how many items. */
export function summarizeBlock(block: Block): string {
	const items = block.max ?? 1;
	if (block.look === 'contents') {
		// A contents block prints pointers, and its tags are the whole filter.
		const name = `${items} ${items === 1 ? 'pointer' : 'pointers'}`;
		const tags = block.tags ?? [];
		return tags.length ? `${name}, tagged ${list(tags.map((tag) => `“${tag}”`))}` : name;
	}
	const parts = [`${items} ${items === 1 ? 'item' : 'items'}`];
	if ((block.look ?? 'auto') !== 'auto') {
		parts.push(`as ${lookWord(block.look)}`);
	}
	if ((block.width ?? 'auto') !== 'auto') parts.push(`${widthWord(block.width)} width`);
	// A size is only a fact for the looks that spend it (ADR-0044).
	if ((block.height ?? 'auto') !== 'auto') parts.push(sizeWord(block.height));
	return parts.join(', ');
}

/**
 * The archive switch, stated as the rule it turns on, with the bound the page
 * can prove. "Up to" is honest: the true count needs the composer, and the
 * settings page never reads items (TASK-DK0106 Definition).
 */
export function describeArchive(block: Block, window: string | undefined): string {
	const cap = block.max ?? 1;
	const more = cap === 1 ? '1 more item' : `up to ${cap} more items`;
	return `Also fill from the archive: an item older than ${describeWindow(
		window
	)} that has never printed. ${capital(more)} can come from it.`;
}

/** A look's name as a noun phrase: "covers", "headlines", "a list with pictures". */
function lookWord(look: string | undefined): string {
	switch (look) {
		case 'story':
			return 'running text';
		case 'brief':
			return 'stacked briefs';
		case 'line':
			return 'headlines';
		case 'row':
			return 'a list with pictures';
		case 'tile':
			return 'covers';
		case 'agenda':
			return 'a calendar';
		default:
			return 'the type it suits';
	}
}

/** A size's name as a noun phrase: "a quarter of the page", "the whole page". */
function sizeWord(height: string | undefined): string {
	switch (height) {
		case 'quarter':
			return 'a quarter of the page';
		case 'half':
			return 'half the page';
		case 'page':
			return 'the whole page';
		default:
			return 'as tall as it needs';
	}
}

function widthWord(width: string | undefined): string {
	switch (width) {
		case 'narrow':
			return 'narrow';
		case 'half':
			return 'half-page';
		case 'wide':
			return 'wide';
		case 'full':
			return 'full-page';
		default:
			return 'automatic';
	}
}

function blocksOf(section: Section): Block[] {
	return section.blocks ?? [];
}

/** "a, b and c" — the way the page writes a list. */
function list(items: string[]): string {
	if (items.length === 0) return '';
	if (items.length === 1) return items[0];
	return `${items.slice(0, -1).join(', ')} and ${items.at(-1)}`;
}

function capital(text: string): string {
	return text.charAt(0).toUpperCase() + text.slice(1);
}
