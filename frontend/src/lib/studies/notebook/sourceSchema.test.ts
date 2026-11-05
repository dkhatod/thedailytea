import { describe, expect, it } from 'vitest';
import { SOURCE_FIELDS, authorLink, authorNoteName, missingRequired, sourceFrontmatter } from './sourceSchema';

describe('source note schema', () => {
	it('names every field once, with a type the store understands', () => {
		const names = SOURCE_FIELDS.map((field) => field.name);
		expect(new Set(names).size).toBe(names.length);
		for (const field of SOURCE_FIELDS) {
			expect(['text', 'list', 'number', 'checkbox', 'date', 'datetime']).toContain(field.type);
			expect(field.example).not.toBe('');
			expect(field.hint).not.toBe('');
		}
	});

	it('keeps only the fields that are auto-fillable plus the two you write', () => {
		expect(SOURCE_FIELDS.filter((field) => !field.automatic).map((field) => field.name)).toEqual(['summary', 'whyKept']);
		expect(SOURCE_FIELDS.map((field) => field.name)).not.toContain('citekey');
		expect(SOURCE_FIELDS.map((field) => field.name)).not.toContain('rating');
	});

	it('requires only the source type and its authors', () => {
		expect(SOURCE_FIELDS.filter((field) => field.required).map((field) => field.name)).toEqual(['sourceType', 'authors']);
	});

	it('writes authors as links to their notes and normalises their names', () => {
		expect(authorNoteName('  Mira   Ellis ')).toBe('Mira Ellis');
		expect(authorLink(' Mira  Ellis ')).toBe('[[Mira Ellis]]');
		expect(authorLink('   ')).toBe('');
		expect(sourceFrontmatter({ sourceType: 'article', authors: 'Mira Ellis, Jon Bell' }).authors).toEqual(['[[Mira Ellis]]', '[[Jon Bell]]']);
	});

	it('writes frontmatter in a stable order and omits empty values', () => {
		const front = sourceFrontmatter({ authors: 'Mira Ellis', sourceType: 'article', publication: '', url: 'https://example.com' });
		expect(Object.keys(front)).toEqual(['type', 'sourceType', 'authors', 'url']);
		expect(front.type).toBe('source');
	});

	it('calls a note a source only when it records one', () => {
		expect(sourceFrontmatter({ authors: 'Mira Ellis' }).type).toBe('note');
		expect(sourceFrontmatter({ sourceType: 'article' }).type).toBe('source');
	});

	it('reports what a promotion still needs', () => {
		expect(missingRequired({ sourceType: 'article' })).toEqual(['authors']);
		expect(missingRequired({ sourceType: 'article', authors: 'Mira Ellis' })).toEqual([]);
		expect(missingRequired({ authors: '   ' })).toEqual(['sourceType', 'authors']);
	});
});
