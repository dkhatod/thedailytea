import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Blocks from './Blocks.svelte';

describe('placed article media', () => {
	it('floats a cut so the type wraps beside it, and keeps the paragraphs', () => {
		const html = render(Blocks, {
			props: {
				blocks: [
					{ kind: 'paragraph', text: 'before' },
					{ kind: 'image', url: 'https://example.test/photo.jpg' },
					{ kind: 'paragraph', text: 'after' }
				],
				preview: true
			}
		}).body;
		expect(html).toContain('cut');
		expect(html).toContain('aspect-[4/5]');
		expect(html).toContain('mb-[10px]');
		expect(html).toContain('before');
		expect(html).toContain('after');
	});

	it('prints the full image in the article view, with no crop and no float', () => {
		const html = render(Blocks, {
			props: {
				blocks: [{ kind: 'image', url: 'https://example.test/photo.jpg' }]
			}
		}).body;
		expect(html).toContain('object-contain');
		expect(html).not.toContain('cut');
		expect(html).not.toContain('aspect-[4/5]');
	});

	it('lets a pull-quote break across all columns of a printed story', () => {
		const html = render(Blocks, {
			props: {
				blocks: [{ kind: 'quote', text: 'A line worth setting apart.' }],
				preview: true
			}
		}).body;
		expect(html).toContain('span-all');
	});

	it('caps a measured picture at its column when its own width would exceed it', () => {
		const html = render(Blocks, {
			props: {
				blocks: [{ kind: 'image', url: 'https://example.test/divider.png', alt: 'divider' }],
				preview: true,
				inlineRows: new Map([[0, 1]]),
				rowPx: 26
			}
		}).body;
		expect(html).toContain('height: 26px');
		expect(html).toContain('max-w-full');
	});
	it('states the plan piece a continued paragraph prints, and only its own words', () => {
		// TASK-DK0321: the DOM carries the plan's numbers, so a probe can read which
		// half it is looking at without guessing from the words.
		const html = render(Blocks, {
			props: {
				blocks: [
					{
						kind: 'paragraph',
						text: 'Events like this, along with brand dinners.',
						part: { index: 2, of: 2, splitAfterLines: 2, splitOffsetUtf16: 39, lines: 4 }
					}
				]
			}
		}).body;
		expect(html).toContain('data-part="2"');
		expect(html).toContain('data-parts="2"');
		expect(html).toContain('data-split-after="2"');
		expect(html).toContain('data-split-at="39"');
		expect(html).toContain('Events like this, along with brand dinners.');
	});
	it('states no piece for a paragraph the plan printed whole', () => {
		const html = render(Blocks, { props: { blocks: [{ kind: 'paragraph', text: 'Whole.' }] } }).body;
		expect(html).not.toContain('data-part');
	});
});
