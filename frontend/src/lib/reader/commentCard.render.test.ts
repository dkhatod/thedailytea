import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import CommentCard from './CommentCard.svelte';

const noop = () => {};

describe('the comment card', () => {
	it('offers no notebook control in a host that has no notebook', () => {
		// The study's Sources tab shares this card. A button that does nothing there
		// would be worse than no button.
		const body = render(CommentCard, { props: { note: 'A comment' } }).body;

		expect(body).not.toContain('Keep in a note');
		expect(body).toContain('A comment');
	});

	it('offers to keep the passage when the host can keep it', () => {
		const body = render(CommentCard, {
			props: { note: 'A comment', onKeep: noop }
		}).body;

		expect(body).toContain('Keep in a note');
		// The existing tools are still there, in the same row.
		expect(body).toContain('Edit comment');
		expect(body).toContain('Delete comment');
	});

	it('shows the comment only, because the passage is on screen beside it', () => {
		const body = render(CommentCard, { props: { note: 'A comment' } }).body;

		// No second copy of the words, and no control that repeats what clicking the
		// underlined passage already does.
		expect(body).not.toContain('Show this passage');
		expect(body).not.toContain('<button class="quote"');
	});
});
