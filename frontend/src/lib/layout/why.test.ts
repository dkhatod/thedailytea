/**
 * "Why here?" turns stored codes into a reader's sentences (TASK-DK0095).
 *
 * The vocabulary is `docs/composition.md` §5, and this test reads it: a code
 * added to the reason table without copy fails here instead of printing a bare
 * token in the popover.
 */
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { popoverOwnsEscape, sectionTitleFor, sentenceFor, whyFor, windowPhrase } from './why';
import type { EditionItem, FrozenLayout, Reason } from './types';

const COMPOSITION = fileURLToPath(
	new URL('../../../../docs/composition.md', import.meta.url)
);

/** Every code in the "Included reasons" table of `docs/composition.md` §5. */
function documentedCodes(): string[] {
	const source = readFileSync(COMPOSITION, 'utf8');
	const start = source.indexOf('**Included reasons.**');
	const end = source.indexOf('**Cut reasons.**');
	expect(start).toBeGreaterThan(-1);
	expect(end).toBeGreaterThan(start);
	return [...source.slice(start, end).matchAll(/^\| `([a-z_]+)` \|/gm)].map((match) => match[1]);
}

function reason(code: string, params: Record<string, unknown> = {}): Reason {
	return { kind: 'included', code, params };
}

function item(overrides: Partial<EditionItem> = {}): EditionItem {
	return {
		sectionKey: 'front',
		position: 0,
		type: 'article',
		title: 'Harbour dredging approved',
		url: 'https://example.com/one',
		publishedAt: '2026-11-08T06:00:00Z',
		source: 'Long Margin',
		reasons: [reason('matched_feed', { alias: 'long-margin' }), reason('unseen')],
		...overrides
	};
}

describe('the reason vocabulary', () => {
	it('reads the documented table', () => {
		// A parse that silently found nothing would prove nothing.
		expect(documentedCodes().length).toBeGreaterThanOrEqual(7);
		expect(documentedCodes()).toContain('matched_feed');
	});

	it('has a sentence for every documented code', () => {
		const missing = documentedCodes().filter((code) => sentenceFor(reason(code)) === '');
		expect(missing).toEqual([]);
	});

	it('never prints a reason code as prose', () => {
		for (const code of documentedCodes()) {
			expect(sentenceFor(reason(code))).not.toContain(code);
		}
	});
});

describe('windowPhrase', () => {
	it('reads a window token as a reader would say it', () => {
		expect(windowPhrase('24h')).toBe('24 hours');
		expect(windowPhrase('1d')).toBe('1 day');
		expect(windowPhrase('7d')).toBe('7 days');
		expect(windowPhrase('2w')).toBe('2 weeks');
		expect(windowPhrase('today')).toBe('today');
	});

	it('passes an unknown token through rather than inventing a phrase', () => {
		expect(windowPhrase('monthly')).toBe('monthly');
		expect(windowPhrase(null)).toBe('look-back');
	});
});

describe('whyFor', () => {
	it('names the source, the deciding reason, and the supporting ones', () => {
		const facts = whyFor(item());
		expect(facts.source).toBe('Long Margin');
		// The window is more specific than "unseen", so it decides when present.
		expect(facts.deciding).toBe('It has not appeared in an earlier edition of this paper.');
		expect(facts.supporting).toContain('Its source is one this section asks for.');
	});

	it('lets the window decide over the rank when both are stored', () => {
		const facts = whyFor(
			item({
				reasons: [
					reason('matched_feed', { alias: 'long-margin' }),
					reason('within_window', { window: '24h' }),
					reason('rank_newest')
				]
			})
		);
		expect(facts.deciding).toBe('It is inside the 24 hours look-back.');
		expect(facts.supporting).toContain('It is among the newest stories the section could reach.');
	});

	it('names the archive when the block reached past the window', () => {
		const facts = whyFor(
			item({
				reasons: [reason('matched_feed', { alias: 'long-margin' }), reason('archive', { window: '7d' })]
			})
		);
		expect(facts.deciding).toContain('older than the 7 days look-back');
		expect(facts.deciding).toContain('never printed');
	});

	it('reads the frozen presentation, including a rule that moved the look', () => {
		const facts = whyFor(
			item({
				display: {
					look: 'line',
					unit: 'line',
					presented_as: {
						look: 'line',
						width: 'narrow',
						span: 4,
						look_adjusted_from: 'tile',
						look_because: 'too_narrow'
					}
				}
			})
		);
		expect(facts.presented).toEqual([
			'Printed as line rather than tile: tile does not fit beside the lead.',
			'Narrow width.',
			'Across 4 of 12 columns.'
		]);
	});

	it('says the paper has no record rather than inventing a reason', () => {
		const facts = whyFor(item({ reasons: [] }));
		expect(facts.deciding).toBe('This edition kept no record of why this story is here.');
		expect(facts.supporting).toEqual([]);
	});

	it('falls back to the alias when the item carries no source name', () => {
		const facts = whyFor(item({ source: '' }));
		expect(facts.source).toBeNull();
		expect(facts.supporting).toContain('Its source is one this section asks for.');
	});
});

describe('sectionTitleFor', () => {
	it('names the section by its authored title', () => {
		const layout: FrozenLayout = {
			schema: 3,
			name: 'Front page',
			sections: [{ key: 'front', title: 'Front Page', span: 12, style: 'lead' }]
		};
		expect(sectionTitleFor(item(), layout)).toBe('Front Page');
		expect(sectionTitleFor(item({ sectionKey: 'gone' }), layout)).toBe('gone');
	});
});

describe('popoverOwnsEscape', () => {
	it('is true while a popover is open', () => {
		const doc = { querySelector: () => ({}) } as unknown as Document;
		expect(popoverOwnsEscape(doc)).toBe(true);
	});

	it('is false when nothing is open, so Escape keeps its usual job', () => {
		const doc = { querySelector: () => null } as unknown as Document;
		expect(popoverOwnsEscape(doc)).toBe(false);
	});
});
