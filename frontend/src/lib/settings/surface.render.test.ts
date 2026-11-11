import { createRawSnippet } from 'svelte';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PaperOutline from './PaperOutline.svelte';
import DrawnPreview from './DrawnPreview.svelte';
import SourcePicker from './SourcePicker.svelte';
import FillFact from './FillFact.svelte';
import type { Section } from '../paper/layout';

const section = (key: string, title: string, blocks: number): Section => ({
	key,
	title,
	pages: 1,
	blocks: Array.from({ length: blocks }, (_, at) => ({ key: `${key}-${at}`, max: 1 }))
});

const sections = [section('front', 'Front Page', 2), section('latest', 'Latest', 1)];

const outline = (openKey: string | null) =>
	render(PaperOutline, {
		props: {
			sections,
			openKey,
			sentence: (one: Section) => `${one.title} prints articles.`,
			printed: () => null,
			onopen: () => {},
			onmove: () => {},
			onremove: () => {},
			editor: createRawSnippet(() => ({ render: () => '<p>controls</p>' }))
		}
	}).body;

describe('the paper outline', () => {
	it('lists the sections in print order, numbered', () => {
		const page = outline(null);
		expect(page.indexOf('Front Page')).toBeLessThan(page.indexOf('Latest'));
		expect(page).toContain('>1<');
		expect(page).toContain('>2<');
	});

	it('opens and closes one section at a time, and says which is open', () => {
		const closed = outline(null);
		expect(closed).toContain('aria-expanded="false"');
		expect(closed).not.toContain('aria-expanded="true"');

		const open = outline('latest');
		expect(open).toContain('aria-expanded="true"');
		expect(open).toContain('aria-current="true"');
	});

	it('prints one sentence per section, and its block count', () => {
		const page = outline('front');
		expect(page).toContain('Front Page prints articles.');
		expect(page).toContain('2');
		expect(page).toContain('blocks');
	});

	it('guards the ends of the list: no move past the first or last', () => {
		const page = outline(null);
		expect(page).toContain('aria-label="Move Front Page up"');
		// The first row's ↑ is the one that is disabled.
		expect(page).toMatch(/disabled="" aria-label="Move Front Page up"/);
		expect(page).toMatch(/disabled="" aria-label="Move Latest down"/);
	});
});

describe('the source picker without JavaScript', () => {
	it('renders an off-page and a missing selection as removable checked fields', () => {
		const page = render(SourcePicker, { props: {
			slug: 'paper', sectionKey: 'front', index: 0, aliases: ['outside', 'missing'], tags: [],
			initial: [], resolved: [{ id: '1', alias: 'outside', name: 'Outside', tags: [], channels: [] }],
			initialCursor: 'next', initialQuery: '', onchange: () => {}
		} }).body;
		expect(page).toContain('Outside');
		expect(page).toContain('Name unavailable · missing');
		expect(page).toContain('value="missing" checked');
		expect(page).toContain('Show more sources');
	});
});

describe('the drawn page', () => {
	it('draws nothing before the first answer, and says what it is doing', () => {
		const page = render(DrawnPreview, {
			props: { edition: null, status: 'composing', paperName: 'The Long Margin' }
		}).body;
		expect(page).toContain('The Long Margin');
		expect(page).toContain('Composing your draft…');
		expect(page).not.toContain('data-testid="block-handle"');
	});

	it('keeps the drawing when a compose fails, and says why', () => {
		const page = render(DrawnPreview, {
			props: {
				edition: null,
				status: 'failed',
				message: 'The composer is busy.',
				paperName: 'The Long Margin'
			}
		}).body;
		expect(page).toContain('The composer is busy.');
		expect(page).toContain('Your draft is safe.');
	});
});

describe('the fill fact beside a section', () => {
	const section = { key: 'latest', title: 'Latest', pages: 10, blocks: [] } as Section;
	const row = {
		sectionKey: 'latest',
		title: 'Latest',
		allowance: 10,
		used: 1,
		startsOn: 'B1',
		placed: 3,
		available: 9,
		quiet: false
	};
	const fact = (props: Record<string, unknown>) =>
		render(FillFact, {
			props: {
				fill: row,
				section,
				showing: false,
				onsee: () => {},
				...props
			}
		}).body;
	it('states what the section spent and offers the room it has', () => {
		const page = fact({});
		expect(page).toContain('1 of 10 pages');
		expect(page).toContain('3 of 9 items in this window');
		expect(page).toContain('See how full it could be');
		// The point of the fact: it says which way the paper is short.
		expect(page).toContain('data-short="true"');
	});
	it('says what the section refused, and never throws on two equally named sources', () => {
		// Two sources may share a display name and the same counts (ADR-0070); a
		// keyed each over the sentences would throw on the duplicate.
		const page = fact({
			fill: {
				...row,
				heldBack: [
					{ source: 'alpha', name: 'Same Name', paid: 0, unverified: 2 },
					{ source: 'beta', name: 'Same Name', paid: 1, unverified: 0 }
				]
			}
		});
		expect(page).toContain('data-testid="held-back"');
		expect(page).toContain('Same Name held back 2 posts (2 it could not vouch for).');
		expect(page).toContain('Same Name held back 1 post (1 for paying subscribers).');
	});

	it('says nothing about a refusal when there was none', () => {
		expect(fact({ fill: { ...row, heldBack: [] } })).not.toContain('data-testid="held-back"');
	});

	it('stops offering the fuller view while the section is drawn at full size', () => {
		// The way back belongs to the proof's own note (surface.render.test.ts
		// and settings.preview.e2e.ts): the fact states numbers, and one exit.
		const page = fact({ showing: true });
		expect(page).toContain('data-showing="true"');
		expect(page).not.toContain('See how full it could be');
	});
	it('says nothing before the first compose answers', () => {
		// An unanswered compose is not a section with zero pages. An empty fact
		// would read as "this section is empty", which is a claim the page cannot
		// make yet.
		expect(fact({ fill: null })).not.toContain('pages');
		expect(fact({ fill: null })).not.toContain('fill-fact');
	});
});
