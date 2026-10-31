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

/** The rendered text with tags and Svelte's comment markers removed. */
function plain(html: string): string {
	return html.replace(/<[^>]*>/g, '');
}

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

	it('offers anchored production comments without turning selected prose into a button', () => {
		const body = render(ArticleReader, { props: { ...props, anchoredComments: true } }).body;
		expect(body).toContain('data-annotation-study="false"');
		// The prose stays a `mark`; only the words inside it carry the control, and
		// the card names the passage it is about.
		expect(body).toMatch(/<mark[^>]*data-mark-id="mark-1"[^>]*><span[^>]*>opening<\/span><\/mark>/);
		expect(body).toContain('aria-label="Open comment"');
		expect(body).toContain('“opening”');
		expect(body).toContain('Worth remembering.');
	});

	it('keeps the source link real and its address out of the body text', () => {
		const body = render(ArticleReader, { props }).body;
		expect(body).toContain('href="https://example.com/story"');
		expect(body).toContain('Read at source');
	});

	it('hides the ad and promo blocks the paper never prints', () => {
		const body = render(ArticleReader, {
			props: {
				...props,
				marks: [],
				item: {
					...ITEM,
					body: [
						{ kind: 'paragraph', text: 'The opening paragraph of the story.' },
						{ kind: 'paragraph', text: 'Sponsor a Newsletter' },
						{ kind: 'paragraph', text: 'Subscribe to The Ankler' },
						{
							kind: 'image',
							url: 'https://x.test/Plaid-Mock--1100x100---21-.png',
							alt: 'The states come for OpenAI'
						}
					]
				}
			}
		}).body;
		expect(body).toContain('opening paragraph of the story');
		expect(body).not.toContain('Sponsor a Newsletter');
		expect(body).not.toContain('Subscribe to The Ankler');
		expect(body).not.toContain('1100x100');
	});

	it('keeps story prose that merely mentions a sponsor or a subscription', () => {
		const body = render(ArticleReader, {
			props: {
				...props,
				item: {
					...ITEM,
					body: [
						{ kind: 'paragraph', text: 'Sponsored content must be labelled, the regulators said.' },
						{ kind: 'paragraph', text: 'The subscription economy reshapes how we watch television.' },
						{ kind: 'paragraph', text: 'The plot, the cast, and the quiet ending all land.' }
					]
				}
			}
		}).body;
		expect(plain(body)).toContain('Sponsored content must be labelled');
		expect(plain(body)).toContain('subscription economy');
	});

	it('keeps a hidden block visible when the reader has marked it', () => {
		const marked: Mark = { ...MARK, blockIndex: 1, quote: 'Subscribe' };
		const body = render(ArticleReader, {
			props: {
				...props,
				marks: [marked],
				item: {
					...ITEM,
					body: [
						{ kind: 'paragraph', text: 'The opening paragraph of the story.' },
						{ kind: 'paragraph', text: 'Subscribe now' },
						{ kind: 'paragraph', text: 'The plot, the cast, and the quiet ending all land.' }
					]
				}
			}
		}).body;
		expect(body).toContain('data-block-index="1"');
		expect(plain(body)).toContain('Subscribe now');
	});

	it('carries the theme and font as state, so the palette moves together', () => {
		const body = render(ArticleReader, {
			props: { ...props, theme: 'night', font: 'sans' }
		}).body;
		expect(body).toContain('data-theme="night"');
		expect(body).toContain('data-font="sans"');
	});
});
