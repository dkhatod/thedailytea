import { describe, expect, it } from 'vitest';
import { noteToMarkdown, rewriteLinks, slugify, vaultFilename, vaultPlan } from './vaultWriter';

const note = { id: 'walk', title: 'Walking makes room for thought', body: 'A walk is not a delay.' };

describe('vault writer', () => {
	it('names files after titles and keeps slugs unique and safe', () => {
		expect(slugify('Walking makes room for thought')).toBe('walking-makes-room-for-thought');
		expect(slugify('  Ends.  ')).toBe('ends');
		expect(slugify('???')).toBe('untitled');
		expect(vaultFilename(note)).toBe('walking-makes-room-for-thought.md');
	});

	it('writes frontmatter that identifies the note and its source fields', () => {
		const markdown = noteToMarkdown({ ...note, properties: { sourceType: 'article', authors: 'Mira Ellis' } });
		const [open, ...rest] = markdown.split('\n');
		expect(open).toBe('---');
		expect(rest).toContain('type: source');
		expect(rest).toContain('sourceType: article');
		expect(rest).toContain('authors: ["[[Mira Ellis]]"]');
		expect(rest).toContain('id: walk');
		expect(markdown).toContain('A walk is not a delay.');
		expect(markdown.endsWith('\n')).toBe(true);
	});

	it('omits absent properties and aliases rather than writing empty keys', () => {
		const markdown = noteToMarkdown(note);
		expect(markdown).toContain('type: note');
		expect(markdown).not.toContain('aliases');
		expect(markdown).not.toContain('url:');
		expect(markdown).toContain('id: walk');
	});

	it('follows a rename through links that carry an alias', () => {
		const renames = new Map([['Old title', 'New title']]);
		expect(rewriteLinks('see [[Old title]] and [[Old title|that one]]', renames)).toBe('see [[New title]] and [[New title|that one]]');
		expect(rewriteLinks('see [[Unrelated]]', renames)).toBe('see [[Unrelated]]');
		expect(rewriteLinks('see [[Old title#heading]]', renames)).toBe('see [[Old title#heading]]');
	});

	it('reports create, update and skip against what is on disk', () => {
		const content = noteToMarkdown(note);
		const plan = vaultPlan([note, { id: 'stop', title: 'A stopping point', body: 'New.' }], {
			'walking-makes-room-for-thought.md': content
		});
		expect(plan.map((write) => write.action)).toEqual(['skip', 'create']);
		const changed = vaultPlan([{ ...note, body: 'Edited.' }], { 'walking-makes-room-for-thought.md': content });
		expect(changed[0].action).toBe('update');
	});

	it('keeps two notes with the same title in separate files', () => {
		const plan = vaultPlan([note, { ...note, id: 'walk-2' }], {});
		expect(plan[0].path).toBe('walking-makes-room-for-thought.md');
		expect(plan[1].path).toBe('walking-makes-room-for-thought (walk-2).md');
		expect(plan.every((write) => write.action === 'create')).toBe(true);
	});
});
