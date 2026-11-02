/**
 * The four stacked looks draw the frozen facet view, not the item payload
 * (ADR-0039 §4, TASK-DK0093).
 *
 * Each payload string below differs from its facet, so a component that reads
 * `item.title` prints the wrong text. Rendered with `svelte/server`, the same
 * way `facets.render.test.ts` proves the older renderers.
 */
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Agenda from './Agenda.svelte';
import Contents from './Contents.svelte';
import Line from './Line.svelte';
import Row from './Row.svelte';
import Tile from './Tile.svelte';
import { isEntryLook, isLookName, lookFor } from './index';
import type { EditionItem, Facets } from '../layout/types';

function item(facets: Omit<Facets, 'whenKind'> & { whenKind?: Facets['whenKind'] }, extra: Partial<EditionItem> = {}): EditionItem {
	return {
		sectionKey: 'arts',
		position: 1,
		type: 'article',
		title: 'payload title',
		url: 'https://example.test/a',
		publishedAt: '2026-11-14T09:00:00Z',
		source: 'The Wire',
		byline: 'payload byline',
		summary: 'payload summary',
		reasons: [],
		facets: { whenKind: 'published', ...facets },
		...extra
	};
}

/** The drawn words, with tags and runs of whitespace collapsed. */
function text(body: string): string {
	return body
		.replace(/<[^>]+>/g, ' ')
		.replace(/\s+/g, ' ')
		.trim();
}

describe('a look prints its facets', () => {
	it('line joins title, subtitle and badge into one line', () => {
		const { body } = render(Line, {
			props: { item: item({ title: 'Facet title', subtitle: 'Facet by', badge: 'Review' }) }
		});
		expect(text(body)).toBe('Facet title · Facet by · Review');
		expect(text(body)).not.toContain('payload title');
	});

	it('row prints the facet title and meta, and omits a summary at a narrow span', () => {
		const facets = { title: 'Facet title', subtitle: 'Facet by', summary: 'Facet summary' };
		const narrow = text(render(Row, { props: { item: item(facets), span: 6 } }).body);
		expect(narrow).toContain('Facet title');
		expect(narrow).toContain('Facet by');
		expect(narrow).not.toContain('Facet summary');

		const wide = text(render(Row, { props: { item: item(facets), span: 8 } }).body);
		expect(wide).toContain('Facet summary');
	});

	it('row keeps the thumbnail box when the item has no art', () => {
		const { body } = render(Row, { props: { item: item({ title: 'No art' }), span: 6 } });
		expect(body).not.toContain('<img');
		expect(body).toContain('48px');
	});

	it('tile crops to the block aspect and prints the caption beneath', () => {
		const { body } = render(Tile, {
			props: { item: item({ title: 'Caption', subtitle: 'Below' }), aspect: [4, 3] }
		});
		expect(body.replace(/\s/g, '')).toContain('aspect-ratio:4/3');
		expect(text(body)).toContain('Caption');
		expect(text(body)).toContain('Below');
		expect(text(body)).not.toContain('payload title');
	});

	it('agenda prints the clock stub and the frozen day header', () => {
		const { body } = render(Agenda, {
			props: {
				item: item(
					{ title: 'Later', when: '2026-11-14T19:30:00Z', whenKind: 'starts' },
					{ display: { day: 'Sat 14 Nov' } as EditionItem['display'] }
				),
				timezone: 'UTC'
			}
		});
		const drawn = text(body);
		expect(drawn).toContain('Sat 14 Nov');
		expect(drawn).toContain('19:30');
		expect(drawn).toContain('Later');
	});

	it('agenda draws no header when none was charged', () => {
		const { body } = render(Agenda, {
			props: { item: item({ title: 'Sometime' }), timezone: 'UTC' }
		});
		expect(text(body)).not.toContain('Sat');
	});
});

describe('the contents look', () => {
	it('draws the headline and the page its story prints on', () => {
		const { body } = render(Contents, {
			props: {
				item: item({ title: 'A local model beats a frontier lab' }, {
					display: { look: 'contents', unit: 'contents', pointer: 'C1' }
				})
			}
		});
		const drawn = text(body);
		expect(drawn).toContain('A local model beats a frontier lab');
		expect(drawn).toContain('C1');
		// The payload title is not what prints: the frozen facet is.
		expect(drawn).not.toContain('payload title');
	});

	it('draws no page when the pointer has none', () => {
		const { body } = render(Contents, {
			props: { item: item({ title: 'A story with no page' }, { display: { look: 'contents' } }) }
		});
		const drawn = text(body);
		expect(drawn).toContain('A story with no page');
		expect(drawn).not.toMatch(/[A-F]\d/);
	});
});

describe('lookFor', () => {
	it('reads a frozen look and ignores one this build cannot print', () => {
		expect(lookFor({ look: 'row' })).toBe('row');
		expect(lookFor({ look: 'future_look' })).toBeNull();
		expect(lookFor(undefined)).toBeNull();
		expect(lookFor({})).toBeNull();
	});

	it('names only the stacked looks as entry looks', () => {
		expect(isEntryLook('line')).toBe(true);
		expect(isEntryLook('story')).toBe(false);
		expect(isEntryLook(null)).toBe(false);
		expect(isLookName('agenda')).toBe(true);
	});
});
