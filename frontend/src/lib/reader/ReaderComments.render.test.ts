import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';
import ReaderComments from './ReaderComments.svelte';
import type { Mark } from './marks';

const MARK: Mark = {
	id: 'mark-1',
	blockIndex: 0,
	startOffset: 4,
	endOffset: 11,
	quote: 'opening',
	colour: 'amber',
	note: 'Worth remembering.'
};

const props = {
	where: 'gutter' as const,
	commented: [MARK],
	pendingNote: null,
	editingId: null,
	tops: { 'mark-1': 120, __composer: 260 },
	headingTop: 96,
	isActive: () => false,
	onSaveDraft: () => {},
	onCancelDraft: () => {},
	onComposerKeys: () => {},
	onQuote: () => {},
	onEdit: () => {},
	onRemove: () => {},
	onSaveEdit: () => {},
	onCancelEdit: () => {}
};

describe('the comments beside the article', () => {
	it('draws nothing when there is no room for them', () => {
		const body = render(ReaderComments, { props: { ...props, where: 'none' } }).body;
		expect(body).not.toContain('data-comment-id');
		expect(body).not.toContain('inline-notes');
	});

	it('places a card at the offset it was measured for', () => {
		const body = render(ReaderComments, { props }).body;
		expect(body).toContain('data-inline-card="mark-1"');
		expect(body).toMatch(/data-inline-card="mark-1"[^>]*style="top:\s*120px/);
		expect(body).toContain('Worth remembering.');
	});

	it('follows the article instead of the margin when the window is narrow', () => {
		const body = render(ReaderComments, { props: { ...props, where: 'below' } }).body;
		expect(body).toContain('below-comments');
		expect(body).not.toContain('data-inline-card="mark-1"');
		expect(body).toContain('data-comment-id="mark-1"');
	});

	it('composes a note in the gutter beside its passage, with one field id', () => {
		const body = render(ReaderComments, {
			props: { ...props, pendingNote: { quote: 'A line worth quoting.' } }
		}).body;
		expect(body).toContain('id="new-note-inline"');
		expect(body).toContain('data-inline-card="__composer"');
		expect(body).toContain('style="top: 260px;"');
		expect(body).toContain('A line worth quoting.');
		expect(body).toContain('aria-label="Add comment"');
	});

	it('composes a note under the article without borrowing the gutter ids', () => {
		const body = render(ReaderComments, {
			props: { ...props, where: 'below', pendingNote: { quote: 'A line worth quoting.' } }
		}).body;
		expect(body).toContain('data-comment-id="__composer"');
		expect(body).not.toContain('new-note-inline');
		expect(body).not.toContain('data-inline-card="__composer"');
	});

	it('labels the row for what the split made it: save, or submit', () => {
		const body = render(ReaderComments, {
			props: { ...props, pendingNote: { quote: 'A line worth quoting.' } }
		}).body;
		expect(body).toContain('type="submit"');
		expect(body).toContain('Save comment');
		expect(body).toContain('Cancel');
	});

	// A card is drawn where it was measured, or not at all. A card that has no
	// offset yet must not take the top of the column, which reads as a comment
	// that moved away from its passage (the report this rule answers).
	it('does not draw a gutter card at the top of the column before it is measured', () => {
		const body = render(ReaderComments, { props: { ...props, tops: {} } }).body;
		expect(body).toContain('data-inline-card="mark-1"');
		expect(body).not.toContain('data-placed');
	});

	it('marks a measured card as placed, so the stylesheet draws it', () => {
		const body = render(ReaderComments, { props }).body;
		expect(body).toMatch(/data-inline-card="mark-1"[^>]*data-placed="true"/);
	});
});
