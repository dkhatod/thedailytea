import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import NotebookSurface from './NotebookSurface.svelte';
import type { NoteDraft } from './syncQueue';

const noop = () => {};

function draft(over: Partial<NoteDraft> = {}): NoteDraft {
	return {
		key: 'k1',
		id: 'server-1',
		title: 'A stopping point',
		body: 'An ending gives an experience a shape.',
		properties: [],
		pending: false,
		error: null,
		...over
	};
}

describe('the notebook surface', () => {
	it('lays out the library, the writing and the kept reading', () => {
		const body = render(NotebookSurface, {
			props: {
				notes: [draft()],
				activeKey: 'k1',
				kept: {
					marks: [
						{
							highlightId: 'h1',
							itemVersionId: 'v1',
							blockIndex: 0,
							quote: 'A stopping point is permission to do something.',
							colour: 'amber',
							itemTitle: 'Attention needs an ending',
							itemUrl: null
						}
					],
					sources: []
				},
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop,
				onReleaseMark: noop
			}
		}).body;

		// Study layout: three rungs, named as the study names them.
		expect(body).toContain('aria-label="Note library"');
		expect(body).toContain('aria-label="Reference margin"');
		expect(body).toContain('All notes');
		// The kept passage, attributed.
		expect(body).toContain('A stopping point is permission to do something.');
		expect(body).toContain('Attention needs an ending');
		expect(body).toContain('Let go');
	});

	it('reports unsaved work in the ribbon, not only in the footer', () => {
		const body = render(NotebookSurface, {
			props: {
				notes: [draft({ pending: true })],
				activeKey: 'k1',
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop
			}
		}).body;

		expect(body).toContain('data-unsaved="1"');
		expect(body).toContain('Unsaved');
	});

	it('says the reading is empty rather than leaving a blank column', () => {
		const body = render(NotebookSurface, {
			props: {
				notes: [],
				activeKey: null,
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop
			}
		}).body;

		expect(body).toContain('Nothing kept yet.');
		expect(body).toContain('No notes yet.');
	});
});
