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
});
