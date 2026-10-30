import { describe, expect, it } from 'vitest';
import { initialNotes, matchesQuery, queryError, sameTitle, searchNotes, sourceNoteId, type StudyNote } from './model';

const note = { ...initialNotes()[1], properties: [{ id: 'p', name: 'Reading status', type: 'text' as const, value: 'In progress' }] };
describe('study note queries', () => {
 it('combines plain, title, tag and quoted property filters', () => {
  expect(matchesQuery(note, 'title:"stopping point" tag:attention [Reading status:"In progress"] ending')).toBe(true);
  expect(matchesQuery(note, '[Reading status]')).toBe(true);
  expect(matchesQuery(note, '[Reading status:finished]')).toBe(false);
  expect(matchesQuery(note, 'tag:design')).toBe(false);
 });
 it('reports invalid or unsupported syntax without matching', () => {
  for (const query of ['path:notes', 'file:x', 'line:2', 'section:x', '"unclosed', '[missing', 'title:', 'unknown:x']) {
   expect(queryError(query), query).not.toBe('');
   expect(searchNotes([note], query)).toEqual([]);
  }
  expect(queryError('title:"stopping point" [Reading status]')).toBe('');
 });
 it('preserves duplicate title identities and excludes drafts', () => {
  const duplicate = { ...note, id: 'duplicate' };
  expect(searchNotes([note, duplicate, { ...note, id: 'draft', saved: false }], 'title:"stopping point"').map(n => n.id)).toEqual([note.id, 'duplicate']);
  expect(sameTitle(' A STOPPING point ', note.title)).toBe(true);
 });
 it('correctly scans 10k generated notes (timing only, not indexed retrieval)', () => {
  const notes: StudyNote[] = Array.from({ length: 10_000 }, (_, i) => ({ ...note, id: String(i), title: `Generated ${i}`, tags: [i % 2 ? 'odd' : 'even'] }));
  const start = performance.now();
  const results = searchNotes(notes, 'tag:even [Reading status:"In progress"]');
  console.info(`10k local linear scan: ${(performance.now() - start).toFixed(1)}ms`);
  expect(results).toHaveLength(5000);
  expect(results.every(n => Number(n.id) % 2 === 0)).toBe(true);
 });
 it('finds notes that pin the same mark with kept:, keeping the token out of the error paths', () => {
  const pinned = { ...note, id: 'pinned', kept: ['mark-a', 'mark-b'] };
  const other = { ...note, id: 'other', kept: ['mark-c'] };
  expect(searchNotes([pinned, other], 'kept:mark-a').map(n => n.id)).toEqual(['pinned']);
  expect(searchNotes([pinned, other], 'kept:MARK-A').map(n => n.id)).toEqual(['pinned']);
  expect(searchNotes([pinned, other], 'kept:mark-z')).toEqual([]);
  // A kept: token combines with the other fields like any term.
  expect(searchNotes([pinned, other], 'tag:attention kept:mark-b').map(n => n.id)).toEqual(['pinned']);
  expect(queryError('kept:mark-a')).toBe('');
  expect(queryError('kept:')).not.toBe('');
 });
});

// Retain the original boundary checks alongside the new query coverage.
describe('notebook study boundaries', () => {
 it('keeps the uncreated source note out of the library', () => {
  const notes = initialNotes();
  expect(searchNotes(notes, '').some(n => n.id === sourceNoteId)).toBe(false);
  notes.find(n => n.id === sourceNoteId)!.saved = true;
  expect(searchNotes(notes, '').some(n => n.id === sourceNoteId)).toBe(true);
 });
 it('finds other-source thoughts by content, tags and source', () => {
  const notes = initialNotes();
  expect(searchNotes(notes, 'walking').map(n => n.id)).toContain('walk');
  expect(searchNotes(notes, 'learning').length).toBeGreaterThan(0);
  expect(searchNotes(notes, 'The long way home').map(n => n.id)).toContain('walk');
 });
 it('normalises cosmetic title differences for matching', () => {
  expect(sameTitle('  A stopping point  ', 'a stopping point')).toBe(true);
  expect(sameTitle('Ａttention', 'Attention')).toBe(true);
 });
 it('keeps each note’s reference material independent', () => {
  const notes = initialNotes(); notes[0].kept.push('mark-one');
  expect(notes[1].kept).toEqual([]);
 });
});
