import { render } from 'svelte/server';
import { expect, it } from 'vitest';
import SourceReader from './SourceReader.svelte';

it('draws non-text blocks without shifting the original block indexes', () => {
	const body = render(SourceReader, { props: {
		source: { id: 'version', item: { title: 'Saved article', type: 'article', source: 'Saved source', sectionKey: 'Marked version', position: 0, url: null, publishedAt: null, reasons: [], body: [
			{ kind: 'paragraph', text: 'First block' }, { kind: 'list', ordered: false, items: ['First step', 'Second step'] },
			{ kind: 'image', url: 'https://example.com/photo.jpg', alt: 'Original photo' }, { kind: 'code', text: 'line one\nline two' }
		] } },
		marks: [], onCreate: async () => null, onChangeNote: async () => {}, onDelete: async () => {}, onPopOut: () => {}, onClose: () => {}
	} }).body;
	expect(body).toMatch(/<li[^>]*>First step<\/li>/);
	expect(body).toContain('Original photo');
	expect(body).toMatch(/<pre[^>]*data-block-index="3"/);
	expect(body).toContain('line one\nline two');
});
