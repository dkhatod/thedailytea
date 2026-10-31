import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import CommentCard from './CommentCard.svelte';

const noop = () => {};

describe('the comment card', () => {
	it('shows the quoted passage, and taking the quote goes back to the words', () => {
		const body = render(CommentCard, {
			props: { note: 'A comment', quote: 'The words', onQuote: noop }
		}).body;

		expect(body).toContain('“The words”');
		expect(body).toContain('Show this passage');
	});

	it('shows the quote as plain text where the host cannot scroll to it', () => {
		const body = render(CommentCard, { props: { note: 'A comment', quote: 'The words' } }).body;

		expect(body).toContain('“The words”');
		expect(body).not.toContain('Show this passage');
	});
});
