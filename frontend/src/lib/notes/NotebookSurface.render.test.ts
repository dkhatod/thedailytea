import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import NotebookSurface from './NotebookSurface.svelte';
import type { NoteDraft } from './syncQueue';
import { NotebookPreferences } from './preferencesStore.svelte';
import { accountAppearance, defaultView } from './preferences';

const preferences = () => new NotebookPreferences({ userId: 'own-user', saved: true, appearance: { ...accountAppearance(defaultView()), theme: 'night' } });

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
	it('renders the account appearance on the first paint and names its scope', () => {
		const body = render(NotebookSurface, { props: { preferences: preferences(), notes: [], activeKey: null, onSelect: noop, onCreate: noop, onDelete: noop, onChange: noop } }).body;
		expect(body).toContain('data-theme="night"');
		expect(body).toContain('Saved to your account');
		expect(body).toContain('Pane layout stays on this device');
	});

	it('lays out the library, the writing and the kept reading', () => {
		const body = render(NotebookSurface, {
			props: {
				preferences: preferences(),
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
					sources: [],
					aside: []
				},
				onSelect: noop,
				onCreate: noop,
				onDelete: noop,
				onChange: noop,
				onReleaseMark: async () => true
			}
		}).body;

		// Study layout: three rungs, named as the study names them.
		expect(body).toContain('aria-label="Note library"');
		expect(body).toContain('aria-label="Reference margin"');
		expect(body).toContain('All notes');
		// The kept passage, attributed.
		expect(body).toContain('A stopping point is permission to do something.');
		expect(body).toContain('Attention needs an ending');
		expect(body).toContain('Unpin');
	});

	it('offers a sort control and a count in the library', () => {
		const body = render(NotebookSurface, { props: { preferences: preferences(), notes: [draft()], activeKey: 'k1', onSelect: noop, onCreate: noop, onDelete: noop, onChange: noop } }).body;
		expect(body).toContain('Sort notes');
		expect(body).toContain('Last edited');
		expect(body).toContain('Newest');
		expect(body).toContain('Title');
	});

	it('reports unsaved work in the notebook bar, not only in the footer', () => {
		const body = render(NotebookSurface, {
			props: {
				preferences: preferences(),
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
				preferences: preferences(),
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

describe('one Sources field', () => {
	const props = () => ({
		preferences: preferences(),
		notes: [draft()],
		activeKey: 'k1',
		kept: { marks: [], sources: [{ itemId: 'i1', itemTitle: 'Town approves Main Street', itemUrl: null }], aside: [] },
		onSelect: noop,
		onCreate: noop,
		onDelete: noop,
		onChange: noop
	});

	it('does not render a second, custom row for the carried sources property', () => {
		const body = render(NotebookSurface, {
			props: {
				...props(),
				notes: [draft({ properties: [{ id: 'sources', name: 'sources', type: 'list', value: 'A book I am reading' }] })]
			}
		}).body;
		// The value shows in the Sources field, not as a "sources" custom-property input.
		expect(body).toContain('A book I am reading');
		expect(body).not.toContain('value="sources"');
	});

	it('draws Sources inside Properties, not as a separate block above it', () => {
		const body = render(NotebookSurface, { props: props() }).body;
		expect(body).toContain('Town approves Main Street');
		expect(body).toContain('Add source…');
		// The old standalone disclosure is gone; the row lives in the Properties panel.
		expect(body).not.toContain('writing-sources');
	});
});
