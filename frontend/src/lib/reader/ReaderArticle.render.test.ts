import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import type { EditionItem } from '../layout/types';
import ReaderArticle from './ReaderArticle.svelte';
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
		{ kind: 'paragraph', text: 'Sponsor a Newsletter' },
		{ kind: 'heading', level: 2, text: 'What happens next' }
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
	timezone: 'America/New_York',
	theme: 'light' as const,
	font: 'serif' as const,
	intensity: 'visible' as const,
	anchoredPresentation: false,
	flashId: null,
	onOpenComment: () => {},
	onScrollToComment: () => {}
};

/** The attributes on the column's own opening tag. */
function columnTag(html: string): string {
	const tag = html.match(/<article class="reading[^>]*>/);
	if (!tag) throw new Error('the reading column did not render');
	return tag[0];
}

describe('the reading column', () => {
	/**
	 * Failure class 1, two authors: the page's theme is written on the dialog
	 * *and* on the column, because the column's own styles match on it. If only
	 * one side moves, the night washes stop following the page and nothing else
	 * notices — so this asks the column for what the reader was given.
	 */
	it('carries the page it was given, so the column styles follow the palette', () => {
		const body = render(ReaderArticle, {
			props: { ...props, theme: 'night', font: 'sans', intensity: 'quiet', annotationStudy: true }
		}).body;
		const tag = columnTag(body);
		expect(tag).toContain('data-theme="night"');
		expect(tag).toContain('data-font="sans"');
		expect(tag).toContain('data-mark-intensity="quiet"');
		expect(tag).toContain('data-annotation-study="true"');
	});

	it('prints each stored block with the index a mark anchors to', () => {
		const body = render(ReaderArticle, { props }).body;
		expect(body).toContain('data-block-index="0"');
		expect(body).toContain('data-block-index="2"');
		// The ad the paper never printed keeps no index at all: it is not drawn.
		expect(body).not.toContain('Sponsor a Newsletter');
	});

	it('splits a mark into one run of its own words, printed once', () => {
		const body = render(ReaderArticle, { props }).body;
		expect(body.match(/data-mark-id="mark-1"/g)).toHaveLength(1);
		expect(body).toMatch(/<mark[^>]*>opening<\/mark>/);
	});

	it('prints a stored range across list items on the list block itself', () => {
		const body = render(ReaderArticle, {
			props: {
				...props,
				item: { ...ITEM, body: [{ kind: 'list', ordered: false, items: ['First step', 'Second step'] }] },
				marks: [{ ...MARK, id: 'list-mark', blockIndex: 0, startOffset: 10, endOffset: 16, quote: 'Second' }]
			}
		}).body;
		expect(body).toContain('data-block-index="0"');
		expect(body).toMatch(/<mark[^>]*data-mark-id="list-mark"[^>]*>Second<\/mark>/);
	});

	it('offers the meta line and the way to the source', () => {
		const body = render(ReaderArticle, { props }).body;
		expect(body).toContain('October 12, 2026');
		expect(body).toContain('href="https://example.com/story"');
		expect(body).toContain('Read at source');
	});

	it('reports a commented passage as a control only when comments are anchored', () => {
		const plain = render(ReaderArticle, { props }).body;
		expect(plain).not.toContain('aria-label="Open comment"');
		const anchored = render(ReaderArticle, { props: { ...props, anchoredPresentation: true } }).body;
		expect(anchored).toContain('aria-label="Open comment"');
	});

	it('shows the item source credit in the article overlay with a safe link', () => {
		const body = render(ReaderArticle, {
			props: {
				...props,
				item: {
					...ITEM,
					credit: { text: 'Data from Example', url: 'https://example.org/data' }
				}
			}
		}).body;
		expect(body.match(/Data from Example/g)).toHaveLength(1);
		expect(body).toContain('item-credit');
		expect(body).toContain('data-credit-line');
		expect(body).toContain('href="https://example.org/data"');
		expect(body).toContain('rel="noopener noreferrer"');
	});

	it('draws no item credit when the source declares none', () => {
		const body = render(ReaderArticle, { props }).body;
		expect(body).not.toContain('data-credit-line');
	});

	it('keeps an unsafe item credit URL as plain text', () => {
		const body = render(ReaderArticle, {
			props: {
				...props,
				item: { ...ITEM, credit: { text: 'Unsafe credit', url: 'javascript:alert(1)' } }
			}
		}).body;
		expect(body).toContain('Unsafe credit');
		expect(body).not.toContain('href="javascript:');
	});
});
