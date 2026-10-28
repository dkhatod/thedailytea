import { describe, expect, it } from 'vitest';
import { backlinks, resolveNoteLink } from './noteLinks';

const notes = [
	{ id: 'a', title: 'A stopping point', body: '' },
	{ id: 'b', title: 'Field note', body: '[[a stopping point|A thought]] and [[id:a|Again]].' },
	{ id: 'c', title: 'Other note', body: '`[[A stopping point]]`' }
];

describe('existing notebook links', () => {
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
