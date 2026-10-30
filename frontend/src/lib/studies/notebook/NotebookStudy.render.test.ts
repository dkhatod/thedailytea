import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import NotebookStudy from './NotebookStudy.svelte';

/**
 * Characterization of the study's first paint. The study is a dev-only
 * interaction surface with no e2e, so this render test is the net that every
 * extraction in TASK-DK0066 must keep green. It locks structure and the labels
 * a reader relies on — not pixel geometry, which the client-only behaviors
 * (focus, drag, pointer, storage) cover through manual dev verification.
 */
const paint = () => render(NotebookStudy, { props: {} }).body;

describe('the study notebook (characterization)', () => {
	it('renders the study shell on first paint', () => {
		const html = paint();
		expect(html).toContain('INTERACTION STUDY');
		expect(html).toContain('Fictional material · browser-local drafts · no account changes');
		expect(html).toContain('The Daily Tea');
		expect(html).toContain('All notes');
	});

	it('opens on the writing start screen with the article reader open', () => {
		const html = paint();
		// The untouched source note waits for a source before writing.
		expect(html).toContain('Write about this article');
		// The full route reader is open over the workspace.
		expect(html).toContain('Attention needs an ending');
		expect(html).toContain('At the end of a printed newspaper');
	});

	it('lays out the reference margin with its three contexts', () => {
		const html = paint();
		expect(html).toContain('aria-label="Reference margin"');
		expect(html).toContain('Comments');
		expect(html).toContain('Sources');
		expect(html).toContain('Links');
	});

	it('offers the appearance and saving controls', () => {
		const html = paint();
		expect(html).toContain('Theme');
		expect(html).toContain('Highlights in the article');
		expect(html).toContain('Saving');
		expect(html).toContain('Note list');
	});
});
