import { describe, expect, it } from 'vitest';
import {
	clearName,
	editorSchema,
	fieldName,
	formFields,
	secretName,
	sourceSettingsPath,
	updateFromForm,
	valueOf,
	withValue,
	type JsonSchema
} from './schemaForm';

const SCHEMA: JsonSchema = {
	type: 'object',
	additionalProperties: false,
	required: ['url', 'token'],
	properties: {
		url: { type: 'string', format: 'uri', readOnly: true, title: 'Feed URL' },
		full_text: { type: 'boolean', default: true, title: 'Full article text' },
		limit: { type: 'integer', minimum: 1 },
		mode: { type: 'string', enum: ['a', 'b'] },
		note: { type: 'string' },
		token: { type: 'string', secret: true, title: 'API token' },
		password: { type: 'string', secret: true },
		filters: { type: 'array' }
	}
};
const STORED = { url: 'https://a.example/feed', filters: ['x'] };

function formOf(entries: [string, string][]): FormData {
	const form = new FormData();
	for (const [k, v] of entries) form.append(k, v);
	return form;
}

describe('formFields', () => {
	it('maps each property to a control, in schema order', () => {
		const fields = formFields(SCHEMA);
		expect(fields.map((f) => [f.name, f.kind])).toEqual([
			['url', 'url'],
			['full_text', 'checkbox'],
			['limit', 'number'],
			['mode', 'select'],
			['note', 'text'],
			['token', 'secret'],
			['password', 'secret'],
			['filters', 'json']
		]);
	});

	it('carries labels, required, read-only and options', () => {
		const [url, fullText, limit, mode] = formFields(SCHEMA);
		expect(url).toMatchObject({ label: 'Feed URL', required: true, readOnly: true });
		expect(fullText).toMatchObject({ label: 'Full article text', default: true, required: false });
		expect(limit).toMatchObject({ label: 'limit', integer: true });
		expect(mode.options).toEqual(['a', 'b']);
	});
});

describe('editorSchema', () => {
	it('drops secret fields, from properties and from required', () => {
		const editor = editorSchema(SCHEMA);
		expect(Object.keys(editor.properties as object)).not.toContain('token');
		expect(Object.keys(editor.properties as object)).not.toContain('password');
		expect(editor.required).toEqual(['url']);
	});
});

describe('values', () => {
	const [, fullText, limit, , note] = formFields(SCHEMA);

	it('falls back on the schema default', () => {
		expect(valueOf(fullText, {})).toBe(true);
		expect(valueOf(fullText, { full_text: false })).toBe(false);
	});

	it('removes an empty optional value so the default applies', () => {
		expect(withValue({ note: 'x' }, note, '')).toEqual({});
	});

	it('turns a number field into a number, and keeps garbage for validation to name', () => {
		expect(withValue({}, limit, '5')).toEqual({ limit: 5 });
		expect(withValue({}, limit, 'five')).toEqual({ limit: 'five' });
	});
});

describe('updateFromForm', () => {
	const fields = formFields(SCHEMA);
	const original = JSON.stringify(STORED, null, 2);

	it('reads the controls when the JSON is unchanged, keeping JSON-only fields', () => {
		const update = updateFromForm(
			fields,
			STORED,
			formOf([
				['config_json', original.replace(/\n/g, '\r\n')], // browsers send CRLF
				['original_json', original],
				[fieldName('limit'), '3'],
				[fieldName('url'), 'https://ignored.example'] // read-only: never read
			])
		);
		expect(update).toEqual({
			config: { url: STORED.url, filters: ['x'], full_text: false, limit: 3 },
			secrets: {}
		});
	});

	it('uses the JSON when it was edited', () => {
		const update = updateFromForm(
			fields,
			STORED,
			formOf([
				['config_json', '{"url": "https://a.example/feed", "note": "hi"}'],
				['original_json', original],
				[fieldName('full_text'), 'on']
			])
		);
		expect(update).toEqual({ config: { url: STORED.url, note: 'hi' }, secrets: {} });
	});

	it('rejects JSON that is not one object', () => {
		for (const bad of ['{nope', '[1]', 'null']) {
			const form = formOf([
				['config_json', bad],
				['original_json', original]
			]);
			expect(updateFromForm(fields, STORED, form)).toEqual({ error: 'invalid_json' });
		}
	});

	it('sends only the secrets typed or cleared', () => {
		const update = updateFromForm(
			fields,
			STORED,
			formOf([
				[secretName('token'), 'new-token'],
				[secretName('password'), ''],
				[clearName('password'), 'on']
			])
		);
		expect(update).toMatchObject({ secrets: { token: 'new-token', password: null } });
	});
});

describe('sourceSettingsPath', () => {
	it('escapes the id', () => {
		expect(sourceSettingsPath('a/b')).toBe('/sources/a%2Fb/settings');
	});
});
