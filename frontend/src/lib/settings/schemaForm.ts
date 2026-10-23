/**
 * Source settings forms, generated from a plugin's config schema
 * (docs/adr/0014). Pure: no fetch, no DOM, so it runs on the server (the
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

export type SourceSettings = Schemas['SourceSettingsOut'];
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
export interface SettingsUpdate {
	config: Config;
	/** A string sets a secret, `null` clears it, a name left out keeps it. */
	secrets: Record<string, string | null>;
}

/** A source's settings, as a card over the home page. (`settingsPath` in
 * lib/paper/routes is the paper's.) The home route renders the paper and, when
 * this parameter is present, the settings card on top of it; saving is the
 * home route's `save` action. */
export function sourceSettingsPath(sourceId: string): string {
	return `/home?settings=${encodeURIComponent(sourceId)}`;
}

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
	let config: Config;
	// Browsers submit a textarea with CRLF line breaks; compare without them.
	const lf = (value: FormDataEntryValue | null) =>
		typeof value === 'string' ? value.replace(/\r\n/g, '\n') : null;
	const json = lf(form.get('config_json'));
	if (json !== null && json !== lf(form.get('original_json'))) {
		try {
			const parsed: unknown = JSON.parse(json);
			if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
				return { error: 'invalid_json' };
			}
			config = parsed as Config;
		} catch {
			return { error: 'invalid_json' };
		}
	} else {
		config = { ...stored };
		for (const field of fields) {
			if (field.kind === 'secret' || field.kind === 'json' || field.readOnly) continue;
			const raw =
				field.kind === 'checkbox'
					? form.has(fieldName(field.name))
					: String(form.get(fieldName(field.name)) ?? '');
			config = withValue(config, field, raw);
		}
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
