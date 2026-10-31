import { describe, expect, it } from 'vitest';
import { backlinks, collapsibleLinks, isEditing, noteLink, noteLinkTokens, resolveNoteLink, retargetLinks } from './noteLinks';

const notes = [
	{ id: 'a', title: 'A stopping point', body: '' },
	{ id: 'b', title: 'Field note', body: '[[a stopping point|A thought]] and [[id:a|Again]].' },
	{ id: 'c', title: 'Other note', body: '`[[A stopping point]]`' }
];

describe('existing notebook links', () => {
	it('resolves persisted ids to local navigation keys before reload, including backlinks', () => {
		const local = [{ id: 'draft-1', linkId: 'server-1', title: 'Renamed', body: '' },
			{ id: 'owner', linkId: 'server-2', title: 'Owner', body: '[[id:server-1|Old name]]' }];
		expect(resolveNoteLink('[[id:server-1|Old name]]', local)?.id).toBe('draft-1');
		expect(resolveNoteLink('[[id:draft-1]]', local)).toBeUndefined();
		expect(resolveNoteLink('[[id:server-1|Old name]]', [...local, { id: 'other', linkId: 'server-3', title: 'Renamed', body: '' }])?.id).toBe('draft-1');
		expect(resolveNoteLink('[[Renamed]]', [...local, { id: 'other', linkId: 'server-3', title: 'Renamed', body: '' }])).toBeUndefined();
		expect(backlinks(local, 'draft-1').map(note => note.id)).toEqual(['owner']);
	});
	it('writes a readable title link, and the id form only when a title cannot carry one', () => {
		expect(noteLink('server-1', 'A title')).toBe('[[A title]]');
		expect(noteLink('server-1', 'A | title')).toBe('[[id:server-1]]');
		expect(noteLink('server-1', 'A ] title')).toBe('[[id:server-1]]');
		expect(noteLink('server-1', 'A\ntitle')).toBe('[[id:server-1]]');
		expect(noteLink('server-1', ' A title')).toBe('[[id:server-1]]');
	});
	it('keeps a link resolvable when a title is shared by two notes', () => {
		const twins = [{ id: 'a', title: 'Notes', body: '' }, { id: 'b', title: 'Notes', body: '' }];
		expect(noteLink('a', 'Notes', twins)).toBe('[[id:a|Notes]]');
		expect(noteLink('a', 'Notes', [twins[0]])).toBe('[[Notes]]');
	});
	it('rewrites inbound links on a rename and leaves aliases and id links intact', () => {
		expect(retargetLinks('see [[A stopping point]] and [[A stopping point|that idea]]', 'A stopping point', 'Field note'))
			.toBe('see [[Field note]] and [[Field note|that idea]]');
		expect(retargetLinks('[[id:a|Old name]] and [[Other note]]', 'A stopping point', 'Field note'))
			.toBe('[[id:a|Old name]] and [[Other note]]');
	});
	it('resolves normalized titles and aliases', () => {
		expect(resolveNoteLink('[[  Ａ stopping   point |A thought]]', notes)?.id).toBe('a');
	});
	it('resolves explicit ids after a rename', () => {
		expect(resolveNoteLink('[[id:a|Old name]]', [{ ...notes[0], title: 'Renamed' }])?.id).toBe('a');
	});
	it('never chooses between ambiguous titles or substitutes for an absent id', () => {
		expect(resolveNoteLink('[[A stopping point]]', [...notes, { ...notes[0], id: 'd' }])).toBeUndefined();
		expect(resolveNoteLink('[[id:missing|A stopping point]]', notes)).toBeUndefined();
	});
	it('counts a referring note once and ignores links rendered as inline code', () => {
		expect(backlinks(notes, 'a').map(note => note.id)).toEqual(['b']);
	});
	it('does not report a self-reference or an ambiguous title as a backlink', () => {
		expect(backlinks([{ ...notes[0], body: '[[id:a]]' }, { ...notes[0], id: 'd' }, { ...notes[1], body: '[[A stopping point]]' }], 'a')).toEqual([]);
	});
});

describe('collapsing a link to its label in the editor', () => {
	it('shows only the label of a link the caret is not inside', () => {
		const text = 'omae [[id:d413910c|wa]] shinderu';
		const [link] = collapsibleLinks(text, 0, 0);
		// The raw token starts at 5; `[[id:d413910c|` is hidden, `wa` is the label.
		expect(link).toEqual({ start: 5, labelStart: 19, labelEnd: 21, end: 23 });
		expect(text.slice(link.labelStart, link.labelEnd)).toBe('wa');
	});

	it('leaves the link raw while the caret is inside it', () => {
		const text = 'omae [[id:d413910c|wa]] shinderu';
		expect(collapsibleLinks(text, 10, 10)).toEqual([]);
	});

	it('collapses a plain [[title]] link to just the title', () => {
		const text = 'see [[A stopping point]] now';
		const [link] = collapsibleLinks(text, 0, 0);
		expect(text.slice(link.labelStart, link.labelEnd)).toBe('A stopping point');
	});

	it('names every token, so the editor can colour one the caret is inside', () => {
		const text = 'omae [[id:d413910c|wa]] shinderu';
		expect(noteLinkTokens(text)).toEqual([{ start: 5, labelStart: 19, labelEnd: 21, end: 23 }]);
		expect(noteLinkTokens('no links here')).toEqual([]);
	});

	it('treats a selection that touches a token as editing it, and one that stops short as not', () => {
		const [link] = noteLinkTokens('see [[A note]] now');
		expect(isEditing(link, link.start, link.start)).toBe(true);
		expect(isEditing(link, link.end, link.end)).toBe(true);
		expect(isEditing(link, 0, link.start - 1)).toBe(false);
		expect(isEditing(link, link.end + 1, link.end + 1)).toBe(false);
	});
});
