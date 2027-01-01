/**
 * Source settings forms, generated from a plugin's config schema
 * (docs/plugins.md). Pure: no fetch, no DOM, so it runs on the server (the
 * no-JavaScript form post) and in the browser alike.
 *
 * Two annotations on top-level properties shape the form:
 * - `"secret": true` — a password input. Write-only: the page only ever knows
 *   whether a value is stored, never the value.
 * - `"readOnly": true` — the source's identity. Shown, never edited.
 *
 * Objects and arrays get no form control; they are edited in the JSON view.
 */
import type { components } from '../api/generated/client';

type Schemas = components['schemas'];

export type SourceQuality = {
	tier: 'none' | 'bronze' | 'silver' | 'gold';
	unmet: { code: string; statement: string }[];
	capability: string;
};
export type SourceSettings = Schemas['SourceSettingsOut'] & { quality: SourceQuality };
export type JsonSchema = Record<string, unknown>;
export type Config = Record<string, unknown>;

export type FieldKind = 'checkbox' | 'text' | 'url' | 'number' | 'select' | 'secret' | 'json';

export interface FormField {
	name: string;
	kind: FieldKind;
	label: string;
	description?: string;
	required: boolean;
	readOnly: boolean;
	integer: boolean;
	options: string[];
	default?: unknown;
}

/** What a save sends: the whole non-secret config, and only the secrets to change. */
export type SettingsUpdate = {
	config: Config;
	/** A string sets a secret, `null` clears it, a name left out keeps it. */
	secrets: Record<string, string | null>;
};

function properties(schema: JsonSchema): Record<string, JsonSchema> {
	const props = schema.properties;
	return props && typeof props === 'object' ? (props as Record<string, JsonSchema>) : {};
}

function requiredNames(schema: JsonSchema): string[] {
	return Array.isArray(schema.required) ? schema.required.map(String) : [];
}

function kindOf(prop: JsonSchema): FieldKind {
	if (prop.secret === true) return 'secret';
	if (Array.isArray(prop.enum)) return 'select';
	switch (prop.type) {
		case 'boolean':
			return 'checkbox';
		case 'integer':
		case 'number':
			return 'number';
		case 'string':
			return prop.format === 'uri' ? 'url' : 'text';
		default:
			return 'json';
	}
}

/** One field per top-level property, in schema order. */
export function formFields(schema: JsonSchema): FormField[] {
	const required = new Set(requiredNames(schema));
	return Object.entries(properties(schema)).map(([name, prop]) => ({
		name,
		kind: kindOf(prop),
		label: typeof prop.title === 'string' ? prop.title : name,
		description: typeof prop.description === 'string' ? prop.description : undefined,
		required: required.has(name),
		readOnly: prop.readOnly === true,
		integer: prop.type === 'integer',
		options: Array.isArray(prop.enum) ? prop.enum.map(String) : [],
		default: prop.default
	}));
}

/** The schema the JSON view validates against: secret fields removed,
 * because secrets never appear in the JSON. */
export function editorSchema(schema: JsonSchema): JsonSchema {
	const secret = new Set(
		Object.entries(properties(schema))
			.filter(([, prop]) => prop.secret === true)
			.map(([name]) => name)
	);
	const props = Object.fromEntries(
		Object.entries(properties(schema)).filter(([name]) => !secret.has(name))
	);
	const result: JsonSchema = { ...schema, properties: props };
	if (Array.isArray(schema.required)) {
		result.required = requiredNames(schema).filter((name) => !secret.has(name));
	}
	return result;
}

/** A field's current value, falling back on the schema default. */
export function valueOf(field: FormField, config: Config): unknown {
	return field.name in config ? config[field.name] : field.default;
}

/** Form text, with the CRLF that browsers put in textareas normalized out. */
function lf(value: FormDataEntryValue | null): string | null {
	return typeof value === 'string' ? value.replace(/\r\n/g, '\n') : null;
}

/**
 * The update a JavaScript save carries on its own: the whole non-secret
 * config from `config_json`, plus the secrets typed or cleared by name.
 * Returns `null` when the form does not carry a changed JSON document —
 * that is the no-JS form view, whose JSON-only fields only survive against
 * the server-stored config, so the action keeps its read-merge path there.
 * No schema or stored config needed: the backend's `apply_update` is the
 * validation boundary either way.
 */
export function directUpdateFromForm(form: FormData): SettingsUpdate | { error: 'invalid_json' } | null {
	const json = lf(form.get('config_json'));
	if (json === null || json === lf(form.get('original_json'))) return null;
	let config: Config;
	try {
		const parsed: unknown = JSON.parse(json);
		if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) return { error: 'invalid_json' };
		config = parsed as Config;
	} catch {
		return { error: 'invalid_json' };
	}
	const secrets: Record<string, string | null> = {};
	for (const [key, value] of form.entries()) {
		if (key.startsWith('secret.') && typeof value === 'string' && value !== '') {
			secrets[key.slice('secret.'.length)] = value;
		} else if (key.startsWith('clear.')) {
			const name = key.slice('clear.'.length);
			const replacement = form.get(secretName(name));
			if (typeof replacement !== 'string' || replacement === '') secrets[name] = null;
		}
	}
	return { config, secrets };
}

/** Merge non-secret defaults for display without mutating the saved config or schema. */
export function configWithDefaults(fields: FormField[], config: Config): Config {
	const defaults = Object.fromEntries(
		fields
			.filter((field) => field.kind !== 'secret' && field.default !== undefined)
			.map((field) => [field.name, structuredClone(field.default)])
	);
	return { ...defaults, ...config };
}

/** Set one field in a config. An empty optional value removes the key, so
 * the plugin's default applies. */
export function withValue(config: Config, field: FormField, raw: string | boolean): Config {
	const next = { ...config };
	if (field.kind === 'checkbox') {
		next[field.name] = raw === true;
	} else if (raw === '' && !field.required) {
		delete next[field.name];
	} else if (field.kind === 'number') {
		// A value that is not a number stays a string, so validation names it.
		const n = Number(raw);
		next[field.name] = raw !== '' && Number.isFinite(n) ? n : raw;
	} else {
		next[field.name] = raw;
	}
	return next;
}

/**
 * The config a **create** form describes, typed from the schema.
 *
 * This is the no-JavaScript path and the only path: the form posts one control
 * per editable schema field, and this reads them back by the field's *kind*
 * (`checkbox` -> boolean, `number` -> number, else string). Inferring a type
 * from the submitted text ("digits look like a number") breaks a checkbox and
 * a string that happens to be numeric, so the schema decides.
 *
 * A control that is absent stays absent: the server applies the schema default
 * (`validate_create`), so the default lives in the schema, not in this form.
 * Secrets and JSON-only fields are not settable here at all — the server
 * refuses a secret in a plain config, and a JSON document needs the settings
 * card's editor.
 */
export function configFromForm(
	schema: JsonSchema,
	form: FormData,
	prefix = SETUP_FIELD_PREFIX
): { config: Config } {
	let config: Config = {};
	for (const field of formFields(schema)) {
		if (field.kind === 'secret' || field.kind === 'json') continue;
		const name = prefix + field.name;
		if (field.kind === 'checkbox') {
			if (form.has(name)) config = withValue(config, field, true);
			continue;
		}
		const value = form.get(name);
		if (typeof value !== 'string' || value === '') continue;
		config = withValue(config, field, value);
	}
	return { config };
}

/** The name prefix a create (setup) form uses for its schema controls. */
export const SETUP_FIELD_PREFIX = 'field.';

/**
 * The schema's identity field: the first `readOnly` property.
 *
 * Creation is the only place an identity is set (docs/plugins.md), so the setup
 * card owns exactly this one control and renders every other field through
 * the shared row. Keying off `readOnly` — instead of a hardcoded field name —
 * is what makes a second configured plugin need no component change.
 */
export function identityField(schema: JsonSchema): FormField | undefined {
	return formFields(schema).find((field) => field.readOnly);
}

/** Form-field names. Prefixed so a plugin field cannot collide with ours. */
export const fieldName = (name: string) => `cfg.${name}`;
export const secretName = (name: string) => `secret.${name}`;
export const clearName = (name: string) => `clear.${name}`;

/**
 * The update a submitted form describes.
 *
 * `config_json` (the JSON view) wins when present and parseable as an
 * object; with JavaScript on the page keeps it in sync with the form
 * controls. Without JavaScript, the controls are read one by one, starting
 * from the stored config so JSON-only fields (objects, arrays) survive.
 */
export function updateFromForm(
	fields: FormField[],
	stored: Config,
	form: FormData
): SettingsUpdate | { error: 'invalid_json' } {
	const direct = directUpdateFromForm(form);
	if (direct !== null) return direct;
	let config = { ...stored };
	for (const field of fields) {
		if (field.kind === 'secret' || field.kind === 'json' || field.readOnly) continue;
		const raw =
			field.kind === 'checkbox'
				? form.has(fieldName(field.name))
				: String(form.get(fieldName(field.name)) ?? '');
		config = withValue(config, field, raw);
	}

	const secrets: Record<string, string | null> = {};
	for (const field of fields) {
		if (field.kind !== 'secret') continue;
		const value = String(form.get(secretName(field.name)) ?? '');
		if (value !== '') secrets[field.name] = value;
		else if (form.has(clearName(field.name))) secrets[field.name] = null;
	}
	return { config, secrets };
}
