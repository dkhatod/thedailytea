import { render } from 'svelte/server';
import { describe, expect, it } from 'vitest';

import MarksList from './MarksList.svelte';
import type { StudyMark } from './fixtures';

const noop = () => {};

const sources = [{ id: 'v1', title: 'A story', publication: 'The Daily Tea' }];
const mark: StudyMark = { id: 'mark-a', sourceId: 'v1', blockIndex: 0, startOffset: 0, endOffset: 4, quote: 'A quote', colour: 'yellow', note: 'A comment.' };

function renderList(extra: Record<string, unknown>) {
	return render(MarksList, {
		props: { sources, marks: [mark], kept: [], setAside: [], onOpenArticle: noop, onInspect: noop, onKeep: noop, ...extra }
	}).body;
}

describe('finding the notes that kept a mark', () => {
	it('threads the find handler through to the card next to the pin', () => {
		const body = renderList({ onFind: noop });
		expect(body).toContain('Find notes keeping this comment');
		expect(body).toContain('Pin for this note');
	});

	it('stays silent when the list has no find handler', () => {
		expect(renderList({})).not.toContain('Find notes keeping this comment');
	});
});
