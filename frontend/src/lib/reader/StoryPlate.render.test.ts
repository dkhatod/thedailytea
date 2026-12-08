import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import StoryPlate from './StoryPlate.svelte';

/**
 * The plate's box comes from the picture, not from a ratio chosen before the picture arrived.
 *
 * Measured on the real reader (`docs/studies/image-and-masthead-evidence.md` §8): a 1456x1929
 * portrait in the plate's `aspect-video` box drew 657 x 370 and painted 84% of the box as white;
 * the same plate in the box the plan charged for it (365.4 x 484.4) fills both dimensions and
 * crops nothing.
 */
function paint(props: { box?: { width: number; height: number }; aspectRatio?: string | null }) {
	const body = render(StoryPlate, {
		props: {
			url: 'https://example.test/portrait.jpg',
			alt: 'A portrait',
			ratio: 'aspect-video',
			aspectRatio: props.aspectRatio ?? null,
			box: props.box
		}
	}).body;
	const figure = /<figure[^>]*style="([^"]*)"/.exec(body)?.[1] ?? '';
	const img = /<img[^>]*>/.exec(body)?.[0] ?? '';
	return {
		figure,
		img,
		ratioClass: /(aspect-\[[^\]]*\]|aspect-video)/.exec(img)?.[1] ?? '',
		contain: /object-contain/.test(img),
		cover: /object-cover/.test(img)
	};
}

describe('the plate', () => {
	it('draws the box the plan charged, so a portrait gets a portrait box', () => {
		const drawn = paint({ box: { width: 365.4, height: 484.4 } });
		expect(drawn.figure).toContain('width: 365.4px');
		expect(drawn.figure).toContain('height: 484.4px');
		// A fixed ratio would fight the box: the image fills the box it is given instead.
		expect(drawn.ratioClass).toBe('');
		expect(drawn.contain).toBe(true);
		expect(drawn.cover).toBe(false);
	});

	it('never crops to make a box look full', () => {
		// `cover` is the one rule that removes part of a photograph. It is only ever the frozen
		// contract's choice, which states its own aspect.
		expect(paint({ box: { width: 358.6, height: 484.4 } }).cover).toBe(false);
		expect(paint({ aspectRatio: '16 / 9' }).cover).toBe(true);
	});

	it('keeps the role ratio when the edition states no box', () => {
		const legacy = paint({});
		expect(legacy.figure).not.toContain('px');
		expect(legacy.ratioClass).toBe('aspect-video');
		expect(legacy.contain).toBe(true);
	});
});
