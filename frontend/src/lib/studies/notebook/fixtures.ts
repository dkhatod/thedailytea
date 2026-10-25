import type { EditionItem } from '../../layout/types';
import type { Mark } from '../../reader/marks';

// Fictional, local-only content. No real account, edition or API is involved.
export const article: EditionItem = {
	sectionKey: 'Ideas', position: 0, type: 'article',
	title: 'Attention needs an ending', source: 'The Quiet Hours', byline: 'Mira Ellis',
	publishedAt: '2026-10-24T09:00:00Z', url: null, reasons: [],
	body: [
		{ kind: 'paragraph', text: 'At the end of a printed newspaper, there is only the table. You might turn back to a story, cut out a paragraph, or look out of the window. There is no next item waiting to become a task.' },
		{ kind: 'paragraph', text: 'A stopping point is permission to do something with what you have read. The gap between one article and another can be where an opinion begins.' },
		{ kind: 'paragraph', text: 'A useful margin gives half-formed responses somewhere to land without demanding that they become finished arguments. A question can stay a question until you have something to bring to it.' },
		{ kind: 'heading', level: 2, text: 'Leave room for a thought' },
		{ kind: 'paragraph', text: 'Keeping a passage is not the same as understanding it. Understanding often arrives when we compare it with something else: another article, a conversation, or an experience that did not seem relevant at the time.' },
		{ kind: 'paragraph', text: 'Writing can begin with fragments. Keep the original close enough to question it, but leave enough room for a thought that does not belong to the author.' },
		{ kind: 'quote', text: 'The original passage is a point of departure, not a boundary around what you are allowed to think.' },
		{ kind: 'paragraph', text: 'A notebook should let an idea outgrow its source. Sometimes that means a long reflection. Sometimes it means a few small notes that become useful to one another much later.' }
	]
};

export const walkingArticle: EditionItem = {
	...article, title: 'The long way home', source: 'Field Notes', byline: 'Jon Bell',
	body: [
		{ kind: 'paragraph', text: 'Walking makes room for thoughts that do not arrive while we are trying to have them. An ordinary route can become a way of revisiting something unfinished.' },
		{ kind: 'paragraph', text: 'The useful part is not a productivity technique. It is a change in pace: enough time to notice which questions return when there is nothing demanding an answer.' }
	]
};

export function initialMarks(): Mark[] {
	return [
		{ id: 'mark-stop', blockIndex: 1, startOffset: 0, endOffset: 80,
			quote: 'A stopping point is permission to do something with what you have read.',
			colour: 'amber', note: 'An ending might be a cue to think, rather than a limit. Compare this with my note about walking.' },
		{ id: 'mark-margin', blockIndex: 2, startOffset: 0, endOffset: 112,
			quote: 'A useful margin gives half-formed responses somewhere to land without demanding that they become finished arguments.',
			colour: 'sage', note: null },
		{ id: 'mark-fragments', blockIndex: 5, startOffset: 0, endOffset: 33,
			quote: 'Writing can begin with fragments.', colour: 'amber',
			note: 'I do not need to finish a thought before keeping it. What helps me return to it later?' }
	].map((mark) => ({ ...mark, endOffset: mark.startOffset + mark.quote.length }));
}
