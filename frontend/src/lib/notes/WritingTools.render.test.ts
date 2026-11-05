import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import WritingTools from './WritingTools.svelte';

const noop = () => {};
const props = (rendered: boolean) => ({ rendered, sourceMode: false, ready: true, onRead: noop, onSource: noop, onDelete: noop });

describe('the read/edit control', () => {
	it('offers the reading view with a book while writing', () => {
		const body = render(WritingTools, { props: props(false) }).body;
		expect(body).toContain('aria-label="Read note"');
		// The open-book path, not the pencil.
		expect(body).toContain('M12 6.5v13');
		expect(body).not.toContain('m4 20 4-1L20 7l-3-3L5 16z');
	});

	it('offers the writing view with a pencil while reading', () => {
		const body = render(WritingTools, { props: props(true) }).body;
		expect(body).toContain('aria-label="Edit note"');
		expect(body).toContain('m4 20 4-1L20 7l-3-3L5 16z');
		expect(body).not.toContain('M12 6.5v13');
	});
});
