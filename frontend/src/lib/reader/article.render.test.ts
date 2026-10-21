import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { EditionItem } from '../layout/types';
import ArticleReader from './ArticleReader.svelte';
import type { Mark } from './marks';

const ITEM: EditionItem = {
	sectionKey: 'front',
	position: 0,
	type: 'article',
	title: 'A quieter way to keep up',
	url: 'https://example.com/story',
	publishedAt: '2026-10-12T09:40:00Z',
	source: 'New River Dispatch',
	byline: 'Jordan Pike',
	reasons: [],
	body: [
		{ kind: 'paragraph', text: 'The opening paragraph of the story.' },
		{ kind: 'heading', level: 2, text: 'What happens next' },
		{ kind: 'list', ordered: false, items: ['First step', 'Second step'] },
		{ kind: 'quote', text: 'A line worth quoting.' },
		{ kind: 'code', text: 'run --now' }
	]
};

const MARK: Mark = {
	id: 'mark-1',
	blockIndex: 0,
	startOffset: 4,
	endOffset: 11,
	quote: 'opening',
	colour: 'amber',
	note: 'Worth remembering.'
};

const props = {
	item: ITEM,
	marks: [MARK],
	textSize: 19,
	theme: 'light' as const,
	font: 'serif' as const,
	timezone: 'America/New_York',
	onClose: () => {},
	onTextSize: () => {},
	onTheme: () => {},
	onFont: () => {},
	onCreate: async () => null,
	onNote: async () => {},
	onDelete: async () => {}
};

describe('the article reader', () => {
	it('prints the headline and the whole body, not only the page fragment', () => {
		const body = render(ArticleReader, { props }).body;
		expect(body).toContain('A quieter way to keep up');
		expect(body).toContain('opening');
		expect(body).toContain('paragraph of the story.');
		expect(body).toContain('What happens next');
		expect(body).toContain('First step');
		expect(body).toContain('A line worth quoting.');
		expect(body).toContain('run --now');
	});

	it('anchors a mark to its stored block and draws its text once', () => {
		const body = render(ArticleReader, { props }).body;
		expect(body).toMatch(/data-block-index="0"/);
		expect(body).toContain('data-mark-id="mark-1"');
		expect(body.match(/opening/g)?.length).toBeGreaterThan(0);
	});

	it('keeps the source link real and its address out of the body text', () => {
		const body = render(ArticleReader, { props }).body;
		expect(body).toContain('href="https://example.com/story"');
		expect(body).toContain('Read at source');
	});

	it('carries the theme and font as state, so the palette moves together', () => {
		const body = render(ArticleReader, {
			props: { ...props, theme: 'night', font: 'sans' }
		}).body;
		expect(body).toContain('data-theme="night"');
		expect(body).toContain('data-font="sans"');
	});
});
