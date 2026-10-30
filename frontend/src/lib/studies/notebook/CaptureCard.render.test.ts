import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import CaptureCard from './CaptureCard.svelte';

const noop = () => {};

const mark = { id: 'mark-a', sourceId: 'v1', blockIndex: 0, startOffset: 0, endOffset: 4, quote: 'A quote', colour: 'yellow', note: 'A comment.' };

describe('the capture card', () => {
	it('offers the magnifier beside the pin when a find handler is given', () => {
		const body = render(CaptureCard, {
			props: { mark, kept: true, onKeep: noop, onInspect: noop, onFind: noop }
		}).body;

		expect(body).toContain('Find notes keeping this comment');
		// The pin is still there; the magnifier is an addition, not a replacement.
		expect(body).toContain('Unpin');
	});

	it('makes the passage itself the control instead of a separate Show passage button', () => {
		const body = render(CaptureCard, {
			props: { mark, kept: false, onKeep: noop, onInspect: noop }
		}).body;

		expect(body).toContain('capture-quote');
		expect(body).not.toContain('Show passage');
	});

	it('omits the magnifier where finding the mark is not useful', () => {
		const body = render(CaptureCard, {
			props: { mark, kept: false, onKeep: noop, onInspect: noop }
		}).body;

		expect(body).not.toContain('Find notes keeping this comment');
		expect(body).toContain('Pin for this note');
	});
});
