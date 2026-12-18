/**
 * "Why here?" — the stored reasons, in a reader's words (TASK-DK0095, design §10).
 *
 * The composer stores `{kind, code, params}` on every placement and never prose.
 * This module is the one place those codes become sentences, so a code without
 * copy fails `why.test.ts` instead of printing a bare token on the page.
 *
 * `docs/composition.md` §5 used to own the code table; ADR-0088 amendment 38 deleted
 * that page with the legacy composer. The legacy codes below are still what the
 * reader's fixture editions and stored rows carry, and `why.test.ts` reads the
 * fixtures for them. The curated engine records its own codes (`printed`,
 * `editor.repeat_history`, `story_coverage`, `cut.lead_reassigned`), whose sentences
 * the style owns (`styles/magazine/words.json` `reason_text`); that text is not on
 * the reader wire yet, so whyFor says a reason was recorded rather than claiming none.
 *
 * Two rules the copy keeps:
 *
 * - It says **why**, never **what**. No item content is read here, and none may
 *   be (hard invariant: no item content in reasons or logs).
 * - It names **one** deciding reason. A reader asking "why here?" wants an
 *   answer, not a list to weigh. The rest are shown as supporting lines, in the
 *   order the composer applied them.
 */

import type { EditionItem, FrozenLayout, ItemDisplay, Reason } from './types';

/** The params a reason carries. Unknown keys are ignored, never printed. */
type Params = Record<string, unknown>;

export interface WhyFacts {
	/** The source that matched, when the reason says so. */
	source: string | null;
	/** One sentence: the reason that decided this story's place. */
	deciding: string;
	/** The other reasons, in the order the composer applied them. */
	supporting: string[];
	/** How the composer presented the block: look, width, and reading unit. */
	presented: string[];
}

/** The codes that can decide a placement, most specific first. */
const DECIDING_ORDER = [
	'archive',
	'within_window',
	'rank_priority',
	'rank_soonest',
	'rank_newest',
	'unseen',
	'matched_feed'
];

function text(value: unknown): string | null {
	return typeof value === 'string' && value.trim() !== '' ? value : null;
}

/** A window token ("24h", "7d") as a reader's phrase. */
export function windowPhrase(window: string | null): string {
	if (!window) return 'look-back';
	const match = /^(\d+)([hdw])$/.exec(window);
	if (!match) return window === 'today' ? 'today' : window;
	const count = Number(match[1]);
	const unit = count === 1 ? { h: 'hour', d: 'day', w: 'week' }[match[2]] : { h: 'hours', d: 'days', w: 'weeks' }[match[2]];
	return `${count} ${unit}`;
}

/** "auto"/"automatic" reads as the reader's word for it, not the code's. */
function widthPhrase(width: string | null): string | null {
	if (!width) return null;
	if (width === 'auto' || width === 'automatic') return 'automatic width';
	return `${width} width`;
}

/** The sentence for one reason code, with its params filled in. */
export function sentenceFor(reason: Reason): string {
	const params: Params = reason.params ?? {};
	switch (reason.code) {
		case 'matched_feed': {
			const block = text(params.block);
			return block
				? `Its source is one the ${block} block asks for.`
				: 'Its source is one this section asks for.';
		}
		case 'within_window':
			return `It is inside the ${windowPhrase(text(params.window))} look-back.`;
		case 'archive':
			return `It is older than the ${windowPhrase(text(params.window))} look-back and has never printed: its block was told to reach past the window.`;
		case 'unseen':
			return 'It has not appeared in an earlier edition of this paper.';
		case 'rank_newest':
			return 'It is among the newest stories the section could reach.';
		case 'rank_soonest':
			return 'It starts soonest of the stories the section could reach.';
		case 'rank_priority':
			return 'Its source carries the priority this section ranks by.';
		case 'placed_by_block': {
			const block = text(params.block);
			return block ? `The ${block} block had room for it.` : 'Its block had room for it.';
		}
		default:
			return '';
	}
}

/** How the block printed, with the adjustment named when a rule moved it. */
function presentedFacts(display: ItemDisplay | undefined): string[] {
	const facts = display?.presented_as;
	if (!facts) return [];
	const lines: string[] = [];
	const look = text(facts.look);
	const adjusted = text(facts.look_adjusted_from);
	const because = text(facts.look_because);
	if (look && adjusted) {
		lines.push(
			because === 'too_narrow'
				? `Printed as ${look} rather than ${adjusted}: ${adjusted} does not fit beside the lead.`
				: `Printed as ${look} rather than ${adjusted}.`
		);
	} else if (look) {
		lines.push(`Printed as ${look}.`);
	}
	const width = widthPhrase(text(facts.width));
	const widthWhy = text(facts.width_because);
	if (width) {
		lines.push(
			widthWhy === 'too_narrow'
				? `${capital(width)}, because the page could not hold it wider.`
				: capital(width) + '.'
		);
	}
	const unit = text(display?.unit);
	if (unit && unit !== look) lines.push(`Set as ${unit}.`);
	const span = typeof facts.span === 'number' ? facts.span : null;
	if (span !== null) {
		lines.push(`Across ${span} of ${12} columns.`);
	}
	return lines;
}

function capital(value: string): string {
	return value.charAt(0).toUpperCase() + value.slice(1);
}

/**
 * The three facts the popover prints: which source matched, how the block was
 * presented, and which reason decided the place.
 *
 * A placement with no reason still answers honestly: `deciding` says the paper
 * has no record, rather than inventing one.
 */
export function whyFor(item: EditionItem): WhyFacts {
	const reasons = Array.isArray(item.reasons) ? item.reasons : [];
	// The item carries the source's display name already: the composer resolved
	// it against the edition's frozen snapshot, so a past edition keeps its name.
	const source = item.source && item.source.trim() !== '' ? item.source : null;
	const presented = presentedFacts(item.display);
	const translated = reasons
		.map((reason) => ({ reason, sentence: sentenceFor(reason) }))
		.filter((one) => one.sentence !== '');
	// The most specific stored code decides; a code outside DECIDING_ORDER still speaks
	// when it is the only one with copy. A stored reason this module cannot translate
	// is never reported as "no reason": the paper did record one.
	const chosen =
		DECIDING_ORDER.map((code) => translated.find((one) => one.reason.code === code)).find(
			(one) => one !== undefined
		) ?? translated[0];
	const deciding =
		chosen?.sentence ??
		(reasons.length > 0
			? 'The paper recorded a reason for this story’s place, and this reader has no words for it yet.'
			: item.placement || item.display
				? 'The composer printed it here, and recorded no reason for this edition.'
				: 'This edition kept no record of why this story is here.');
	const supporting = translated
		.filter((one) => one !== chosen)
		.map((one) => one.sentence)
		.filter((line, index, all) => all.indexOf(line) === index);
	return { source, deciding, supporting, presented };
}

/**
 * Whether an open popover owns the Escape key right now.
 *
 * The reader leaves a story with Escape, and the platform closes a popover with
 * Escape. When both listen, the popover must win: a reader who opened "Why
 * here?" meant to close that, not to leave the story. Both handlers ask this
 * first, so one press does one thing.
 */
export function popoverOwnsEscape(doc: Document = document): boolean {
	return doc.querySelector(':popover-open') !== null;
}
