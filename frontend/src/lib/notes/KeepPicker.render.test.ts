import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import KeepPicker from './KeepPicker.svelte';

const noop = () => {};

function notes() {
	return [
		{ id: 'n1', title: 'A stopping point', body: '', properties: [] },
		{ id: 'n2', title: 'Walking makes room for thought', body: '', properties: [] }
	];
}

describe('the keep picker', () => {
	it('lists the notes a passage can go into', () => {
		const body = render(KeepPicker, {
			props: { notes: notes(), onPick: noop, onCreate: noop, onClose: noop }
		}).body;

		expect(body).toContain('Keep in…');
		expect(body).toContain('A stopping point');
		expect(body).toContain('Walking makes room for thought');
		// A new note is a first-class choice, not a fallback.
		expect(body).toContain('New note');
	});

	it('says so when there is nothing to keep into yet', () => {
		const body = render(KeepPicker, {
			props: { notes: [], onPick: noop, onCreate: noop, onClose: noop }
		}).body;

		expect(body).toContain('No notes yet.');
	});

	it('shows a failure where the choice would be, rather than swallowing it', () => {
		const body = render(KeepPicker, {
			props: {
				notes: notes(),
				error: 'Could not keep it. Try again.',
				onPick: noop,
				onCreate: noop,
				onClose: noop
			}
		}).body;

		expect(body).toContain('Could not keep it. Try again.');
	});
});
