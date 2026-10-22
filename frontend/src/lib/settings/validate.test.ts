import { describe, expect, it } from 'vitest';
import type { JsonSchema } from './schemaForm';
import { errorText, settingsValidator } from './validate';

const SCHEMA: JsonSchema = {
	$schema: 'https://json-schema.org/draft/2020-12/schema',
	type: 'object',
	additionalProperties: false,
	required: ['url', 'token'],
	properties: {
		url: { type: 'string', format: 'uri', readOnly: true },
		full_text: { type: 'boolean', default: true },
		limit: { type: 'integer', minimum: 1 },
		token: { type: 'string', secret: true }
	}
};
const STORED = { url: 'https://a.example/feed' };
const validate = settingsValidator(SCHEMA, STORED);

describe('settingsValidator', () => {
	it('accepts a valid config without the required secret (it lives outside the JSON)', () => {
		expect(validate({ url: STORED.url, full_text: false, limit: 2 })).toEqual([]);
	});

	it('names each bad field with the API error codes', () => {
		expect(validate({ url: STORED.url, full_text: 'yes', limit: 0, extra: 1 })).toEqual([
			{ field: 'extra', code: 'additionalProperties' },
			{ field: 'full_text', code: 'type' },
			{ field: 'limit', code: 'minimum' }
		]);
	});

	it('reports a missing required field', () => {
		expect(validate({})).toEqual([{ field: 'url', code: 'required' }]);
	});

	it('refuses a changed read-only field', () => {
		expect(validate({ url: 'https://b.example/feed' })).toEqual([
			{ field: 'url', code: 'read_only' }
		]);
	});

	it('refuses a secret typed into the JSON', () => {
		expect(validate({ url: STORED.url, token: 'x' })).toEqual([
			{ field: 'token', code: 'secret_in_config' }
		]);
	});

	it('refuses a document that is not an object', () => {
		expect(validate([1, 2])).toEqual([{ field: '', code: 'type' }]);
	});
});

describe('errorText', () => {
	it('uses the field label when there is one', () => {
		expect(errorText({ field: 'full_text', code: 'type' }, { full_text: 'Full article text' })).toBe(
			'Full article text has the wrong type.'
		);
		expect(errorText({ field: 'x', code: 'whatever' })).toBe('x is not valid.');
	});
});
