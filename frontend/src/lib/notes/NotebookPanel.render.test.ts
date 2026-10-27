import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import NotebookPanel from './NotebookPanel.svelte';
import type { NoteDraft } from './syncQueue';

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

const noop = () => {};

describe('the notebook surface', () => {
	it('prints the selected note and the material it keeps', () => {
		const body = render(NotebookPanel, {
			props: {
				notes: [draft()],
				activeKey: 'k1',
				kept: {
					marks: [
						{
							highlightId: 'h1',
							itemVersionId: 'v1',
							blockIndex: 1,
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
				onChange: noop
			}
		}).body;

		expect(body).toContain('A stopping point');
		expect(body).toContain('A stopping point is permission to do something.');
		// The quote is attributed to the story it came from.
		expect(body).toContain('Attention needs an ending');
	});

	it('says a note is unsaved while it is queued', () => {
		const body = render(NotebookPanel, {
			props: {
				notes: [draft({ pending: true })],
				activeKey: 'k1',
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop
			}
		}).body;

		expect(body).toContain('Unsaved');
		expect(body).toContain('Saving');
	});

	it('says a note is not saved when the request failed, without hiding the words', () => {
		const body = render(NotebookPanel, {
			props: {
				notes: [draft({ error: 'Could not save. Your words are still here.' })],
				activeKey: 'k1',
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop
			}
		}).body;

		expect(body).toContain('An ending gives an experience a shape.');
		expect(body).toContain('Could not save. Your words are still here.');
	});

	it('says it is not connected rather than showing an empty notebook', () => {
		const body = render(NotebookPanel, {
			props: {
				notes: [],
				activeKey: null,
				unreachable: true,
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop
			}
		}).body;

		expect(body).toContain('Not connected. Your words stay here.');
	});
});
