import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import NotebookMargin from './NotebookMargin.svelte';
import type { NoteDraft } from './syncQueue';

const note: NoteDraft = { key: 'field', id: 'server-field', title: 'Field note', body: 'Reference writing.', properties: [], pending: false, error: null };
const props = { noteKey: 'working', notes: [note], kept: null, onClose: () => {}, onReadNote: () => {}, onBackReference: () => {}, onEditReference: () => {} };

describe('note references in the margin', () => {
	it('renders the requested note even while the working notes kept material is unavailable', () => {
		const body = render(NotebookMargin, { props: { ...props, referenceKey: 'field', loading: true, problem: 'Reading unavailable.' } }).body;
		expect(body).toContain('Reference writing.');
		expect(body).toContain('Edit this note');
		expect(body).toContain('aria-label="Back to references"');
		expect(body).toMatch(/class="margin-current[^"]*" hidden(?:="")? inert(?:="")?/);
	});
	it('does not substitute another note when a reference is no longer available', () => {
		const body = render(NotebookMargin, { props: { ...props, referenceKey: 'missing' } }).body;
		expect(body).toContain('This note is no longer available.');
		expect(body).not.toContain('Reference writing.');
		expect(body).not.toContain('Edit this note');
	});
});
