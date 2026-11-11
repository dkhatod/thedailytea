import { describe, expect, it } from 'vitest';
import {
	configOf,
	fieldSummary,
	hostOf,
	parseRecipe,
	recipeDocument,
	recipeText,
	validateRecipe
} from './recipe';

const stored = {
	id: '6a34a4f8-2f2e-4f0f-9b7d-0b8d2e5f7c11',
	name: 'The Verge list',
	created_at: '2026-11-09T10:00:00Z',
	updated_at: '2026-11-09T10:00:00Z',
	recipe: {
		url: 'https://www.theverge.com/news',
		items: 'article',
		mode: 'render',
		limit: 30,
		fields: {
			title: { selector: 'h2' },
			url: { selector: 'a', attr: 'href' },
			body: { selector: '.body', html: true },
			author: { selector: '.byline', required: false }
		}
	}
};

describe('the recipe card', () => {
	it('reads a stored recipe into the form without inventing fields', () => {
		const config = configOf(stored);
		expect(config.url).toBe('https://www.theverge.com/news');
		expect(config.mode).toBe('render');
		expect(config.limit).toBe(30);
		expect(Object.keys(config.fields)).toEqual(['title', 'url', 'body', 'author']);
	});

	it('writes back only the fields a person filled in, in reading order', () => {
		const document = recipeDocument({
			url: ' https://example.com/list ',
			items: ' article ',
			mode: 'http',
			limit: 50,
			fields: {
				author: { selector: '.byline', required: false },
				url: { selector: 'a', attr: 'href' },
				title: { selector: 'h2' },
				image: { selector: '' }
			}
		});
		expect(document).toEqual({
			url: 'https://example.com/list',
			items: 'article',
			mode: 'http',
			limit: 50,
			fields: {
				title: { selector: 'h2' },
				url: { selector: 'a', attr: 'href' },
				author: { selector: '.byline', required: false }
			}
		});
	});

	it('names the host and the fields without the whole document', () => {
		expect(hostOf(stored)).toBe('theverge.com');
		expect(fieldSummary(stored)).toBe('title · url · body +1');
	});

	it('turns an invalid document into one sentence the reader can act on', () => {
		expect(parseRecipe('{ nope')).toEqual({
			ok: false,
			message: 'The JSON is not valid. Check the commas and braces.'
		});
	});

	it('keeps the JSON view identical to the stored document', () => {
		expect(JSON.parse(recipeText(stored))).toEqual(recipeDocument(configOf(stored)));
	});
});

describe('recipe checks', () => {
	const valid = {
		url: 'https://example.com/list',
		items: 'article',
		fields: {
			title: { selector: 'h2' },
			url: { selector: 'a', attr: 'href' }
		}
	};

	it('accepts a recipe the API accepts', () => {
		expect(validateRecipe('Example', valid)).toEqual([]);
	});

	it('names the field that needs a selector', () => {
		const issues = validateRecipe('Example', {
			...valid,
			fields: { title: { selector: 'h2' } }
		});
		expect(issues.map((issue) => issue.field)).toContain('field_url_selector');
	});

	it('refuses a name the API would refuse', () => {
		expect(validateRecipe(' ', valid).map((issue) => issue.field)).toContain('name');
		expect(validateRecipe('x'.repeat(81), valid).map((issue) => issue.field)).toContain('name');
	});

	it('requires a full page address', () => {
		expect(validateRecipe('Example', { ...valid, url: 'example.com' })).toContainEqual({
			field: 'url',
			message: 'Use a full address starting with http:// or https://.'
		});
	});

	it('refuses a field the host cannot read', () => {
		expect(
			validateRecipe('Example', {
				...valid,
				fields: { ...valid.fields, price: { selector: '.price' } }
			})
		).toContainEqual({
			field: 'fields',
			message: '“price” is not a field a recipe can read.'
		});
	});
});
