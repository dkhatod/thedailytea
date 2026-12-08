/**
 * Whose words a placement prints: the item's own source, and the paper's section only as a
 * fallback.
 *
 * Two modules were saying this sentence — the lead's kicker read `sectionTitle` (the edition's
 * section) while every other placement read `item.source` — so an edition whose items state a
 * source printed the department instead, and the piece that matters most went unattributed in
 * exactly the editions that have no sections (TASK-DK0343, the fifth sibling-path defect of that
 * night: `region.item` had reached the blocks and the placement keys, and not the attribution).
 *
 * So the rule lives here, once, because the lead and the opening must take the same path. A
 * substitution is never silent: the fallback names itself, so a plan can say "this item states no
 * source and the paper's section stood in for it" instead of a reader guessing.
 */
import type { Reason } from './types';

/** The attribution a placement prints, and the reason it prints that one. */
export function attribution(
	item: { source?: string | null; sectionKey?: string },
	section: string
): { text: string; reason: Reason } {
	const own = (item.source ?? '').trim();
	if (own) {
		return {
			text: own,
			reason: { kind: 'attribution', code: 'attribution.item-source', params: {} }
		};
	}
	const fallback = section.trim();
	return {
		text: fallback,
		reason: {
			kind: 'attribution',
			code: 'attribution.section-fallback',
			params: { section: fallback, section_key: item.sectionKey ?? '' }
		}
	};
}

/** Just the text, for a template that has no place to put the reason. */
export function attributionOf(item: { source?: string | null; sectionKey?: string }, section: string): string {
	return attribution(item, section).text;
}
