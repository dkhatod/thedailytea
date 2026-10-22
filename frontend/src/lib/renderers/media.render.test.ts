import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import Media from './Media.svelte';

const image = { url: 'https://example.test/photo.jpg', alt: 'Landscape' };

describe('newspaper photo previews', () => {
	it('fits the whole photo in a fixed-size preview without cropping', () => {
		const html = render(Media, { props: { image, ratio: 'h-[104px]' } }).body;
		expect(html).toContain('object-contain');
		expect(html).not.toContain('object-cover');
		expect(html).toContain('h-[104px]');
	});
});

describe('a picture wider than its box', () => {
	it('shrinks a natural picture to its container instead of overflowing the sheet', () => {
		const html = render(Media, {
			props: { image, ratio: '', fill: true, natural: true }
		}).body;
		expect(html).toContain('w-auto');
		expect(html).toContain('max-w-full');
	});

	it('keeps the hatched placeholder inside its container too', () => {
		const html = render(Media, {
			props: { image: { url: undefined, alt: 'A wide divider' }, ratio: '', fill: true, natural: true }
		}).body;
		expect(html).toContain('max-w-full');
	});
});

describe('photos on the digital paper', () => {
	it('prints in colour, with no grayscale or sepia filter', () => {
		const html = render(Media, { props: { image, ratio: 'aspect-video' } }).body;
		expect(html).not.toContain('grayscale');
		expect(html).not.toContain('sepia');
	});

	it('draws no box around a contained picture', () => {
		const html = render(Media, { props: { image, ratio: 'aspect-video' } }).body;
		expect(html).not.toContain('border-(--rule-strong)');
	});

	it('keeps a bordered hatched placeholder when the image is missing', () => {
		const html = render(Media, {
			props: { image: { url: undefined, alt: 'No file' }, ratio: 'aspect-video' }
		}).body;
		expect(html).toContain('border-(--rule-strong)');
		expect(html).toContain('No file');
	});
});
