import { createRawSnippet } from 'svelte';
import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import PaperOutline from './PaperOutline.svelte';
import DrawnPreview from './DrawnPreview.svelte';
import SourcePicker from './SourcePicker.svelte';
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
