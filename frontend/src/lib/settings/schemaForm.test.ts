import { describe, expect, it } from 'vitest';
import {
	clearName,
	configFromForm,
	configWithDefaults,
	directUpdateFromForm,
	editorSchema,
	fieldName,
	formFields,
	identityField,
	secretName,
	SETUP_FIELD_PREFIX,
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

describe('configWithDefaults', () => {
	it('shows missing non-secret defaults without replacing explicit false, zero, or empty values', () => {
		const fields = formFields({
			type: 'object',
			properties: {
				full_text: { type: 'boolean', default: true },
				limit: { type: 'integer', default: 20 },
				note: { type: 'string', default: 'daily' },
				refresh: { type: 'string', default: 'auto' },
				token: { type: 'string', secret: true, default: 'must-not-appear' }
			}
		});
		const stored = { full_text: false, limit: 0, note: '' };
		expect(configWithDefaults(fields, stored)).toEqual({ ...stored, refresh: 'auto' });
		expect(stored).toEqual({ full_text: false, limit: 0, note: '' });
	});

	it('does not share mutable object defaults with the schema', () => {
		const schema = { type: 'object', properties: { filters: { type: 'object', default: { tag: 'tech' } } } };
		const result = configWithDefaults(formFields(schema), {});
		(result.filters as { tag: string }).tag = 'science';
		expect(schema.properties.filters.default.tag).toBe('tech');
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

describe('directUpdateFromForm', () => {
	const original = JSON.stringify(STORED, null, 2);

	it('returns null when the form carries no changed JSON document', () => {
		// No-JS form view: no config_json at all, or one identical to the baseline.
		expect(directUpdateFromForm(formOf([['cfg.limit', '3'], ['original_json', original]]))).toBeNull();
		expect(directUpdateFromForm(formOf([['config_json', original], ['original_json', original]]))).toBeNull();
		// Browsers submit CRLF; that is not an edit.
		expect(
			directUpdateFromForm(formOf([['config_json', original.replace(/\n/g, '\r\n')], ['original_json', original]]))
		).toBeNull();
	});

	it('carries the whole client config when the JSON was edited', () => {
		const form = formOf([
			['config_json', '{"url": "https://a.example/feed", "limit": 3}'],
			['original_json', original]
		]);
		expect(directUpdateFromForm(form)).toEqual({
			config: { url: 'https://a.example/feed', limit: 3 },
			secrets: {}
		});
	});

	it('collects typed and cleared secrets by name, no schema needed', () => {
		const form = formOf([
			['config_json', JSON.stringify({ ...STORED, note: 'x' })],
			['original_json', original],
			[secretName('token'), 'new-token'],
			[secretName('password'), ''],
			[clearName('password'), 'on']
		]);
		expect(directUpdateFromForm(form)).toEqual({
			config: { ...STORED, note: 'x' },
			secrets: { token: 'new-token', password: null }
		});
	});

	it('keeps typed-secret precedence over clear regardless of form field order', () => {
		for (const controls of [
			[[secretName('token'), 'replacement'], [clearName('token'), 'on']],
			[[clearName('token'), 'on'], [secretName('token'), 'replacement']]
		]) {
			const form = formOf([['config_json', '{}'], ['original_json', ''], ...controls] as [string, string][]);
			expect(directUpdateFromForm(form)).toEqual({ config: {}, secrets: { token: 'replacement' } });
		}
	});

	it('rejects JSON that is not one object', () => {
		for (const bad of ['{nope', '[1]', 'null']) {
			expect(
				directUpdateFromForm(formOf([['config_json', bad], ['original_json', original]]))
			).toEqual({ error: 'invalid_json' });
		}
	});
});

describe('the create form (setup card)', () => {
	const CREATE: JsonSchema = {
		type: 'object',
		additionalProperties: false,
		required: ['city'],
		properties: {
			city: { type: 'string', readOnly: true, title: 'City' },
			window: { type: 'string', enum: ['all', 'today'], default: 'all', title: 'Window' },
			limit: { type: 'integer', default: 50, title: 'Item limit' },
			notify: { type: 'boolean', default: false, title: 'Notify' },
			note: { type: 'string', title: 'Note' },
			token: { type: 'string', secret: true, title: 'Token' },
			filters: { type: 'array', title: 'Filters' }
		}
	};

	it('types each control from the schema, not from the text', () => {
		// The regex this replaced read "50" as a number and "on" as a string: a
		// checkbox became "on" and a numeric-looking string became a number.
		const form = formOf([
			['field.limit', '25'],
			['field.notify', 'on'],
			['field.note', '007'],
			['field.window', 'today']
		]);
		expect(configFromForm(CREATE, form).config).toEqual({
			limit: 25,
			notify: true,
			note: '007',
			window: 'today'
		});
	});

	it('leaves an absent control absent, so the server applies the schema default', () => {
		expect(configFromForm(CREATE, formOf([])).config).toEqual({});
		expect(configFromForm(CREATE, formOf([['field.limit', '']])).config).toEqual({});
	});

	it('never carries a secret or a JSON-only field into a plain config', () => {
		const form = formOf([
			['field.token', 'hunter2'],
			['field.filters', '["x"]']
		]);
		expect(configFromForm(CREATE, form).config).toEqual({});
	});

	it('reads only its own prefix, so the settings card cannot collide', () => {
		const form = formOf([
			['cfg.limit', '9'],
			[`${SETUP_FIELD_PREFIX}limit`, '11']
		]);
		expect(configFromForm(CREATE, form).config).toEqual({ limit: 11 });
	});

	it('finds the identity field from the readOnly annotation, not a name', () => {
		expect(identityField(CREATE)?.name).toBe('city');
		expect(identityField({ type: 'object', properties: {} })).toBeUndefined();
	});
});
