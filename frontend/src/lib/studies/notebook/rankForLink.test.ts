import { describe, expect, it } from 'vitest';
import { rankForLink, type StudyNote } from './model';

const note = (id: string, title: string, body = ''): StudyNote =>
	({ id, title, body, tags: [], sources: [], properties: [], saved: true }) as unknown as StudyNote;

describe('link suggestions', () => {
	const notes = [note('friction', 'Friction can protect intention', 'An unfinished thought about un-'), note('untitled', 'Untitled'), note('walk', 'Walking makes room for thought')];

	it('puts the title that starts with the query first', () => {
		// The bug: typing "Un" surfaced a body match above the title "Untitled".
		expect(rankForLink(notes, 'Un').map((n) => n.id)).toEqual(['untitled']);
	});

	it('prefers a title word start over a title substring', () => {
		const pool = [note('a', 'Counting the cost'), note('b', 'An untitled draft')];
		expect(rankForLink(pool, 'unti').map((n) => n.id)).toEqual(['b', 'a']);
	});

	it('ignores body matches entirely', () => {
		const pool = [note('body', 'Friction can protect intention', 'un- finished'), note('title', 'A stopping point')];
		expect(rankForLink(pool, 'un').map((n) => n.id)).toEqual([]);
		expect(rankForLink([...pool, note('t2', 'Unfinished')], 'un').map((n) => n.id)).toEqual(['t2']);
	});

	it('returns at most three, shortest title first on a tie', () => {
		const pool = [note('1', 'Attention and endings'), note('2', 'Attention'), note('3', 'Attention span'), note('4', 'Attention drift')];
		const ranked = rankForLink(pool, 'attention');
		expect(ranked).toHaveLength(3);
		expect(ranked[0].id).toBe('2');
	});
});
