import { describe, expect, it } from 'vitest';
import { initialNotes, searchNotes, sameTitle, sourceNoteId } from './model';

describe('notebook study boundaries', () => {
	it('keeps the article source note out of the library until writing is saved', () => {
		const notes = initialNotes();
		expect(searchNotes(notes, '').some((n) => n.id === sourceNoteId)).toBe(false);
		const source = notes.find((n) => n.id === sourceNoteId)!;
		source.saved = true;
		expect(searchNotes(notes, '').some((n) => n.id === sourceNoteId)).toBe(true);
	});
	it('finds thoughts from other articles by content, tags and source', () => {
		const notes = initialNotes();
		expect(searchNotes(notes, 'walking').map((n) => n.id)).toContain('walk');
		expect(searchNotes(notes, 'learning').length).toBeGreaterThan(0);
		expect(searchNotes(notes, 'The long way home').map((n) => n.id)).toContain('walk');
	});
	it('rejects cosmetic duplicate titles', () => {
		expect(sameTitle('  A stopping point  ', 'a stopping point')).toBe(true);
		expect(sameTitle('Ａttention', 'Attention')).toBe(true);
	});
	it('keeps each note’s reference material independent', () => {
		const notes = initialNotes();
		notes[0].kept.push('mark-one');
		expect(notes[1].kept).toEqual([]);
	});
});
