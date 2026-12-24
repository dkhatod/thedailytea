/**
 * Live validation for the settings JSON view (docs/plugins.md).
 *
 * Mirrors the API's checks so the page can say what is wrong while the user
 * types. The API stays the authority: it validates every save again with the
 * same schema. Errors have the API's shape, `{field, code}`, so one message
 * table serves both.
 */
import Ajv2020, { type ErrorObject } from 'ajv/dist/2020';
import addFormats from 'ajv-formats';
import { editorSchema, type Config, type JsonSchema } from './schemaForm';

/** One per-field error, in the API's problem+json shape. */
export interface FieldError {
	field: string;
	code: string;
}

function ajv(): Ajv2020 {
	const instance = new Ajv2020({ allErrors: true });
	addFormats(instance);
	// Our annotation (docs/plugins.md §1). Ajv's strict mode rejects unknown keywords.
	instance.addKeyword({ keyword: 'secret', schemaType: 'boolean' });
	return instance;
}

function fieldOf(error: ErrorObject): string {
	const path = error.instancePath.split('/').filter(Boolean);
	if (error.keyword === 'required') path.push(String(error.params.missingProperty));
	if (error.keyword === 'additionalProperties') path.push(String(error.params.additionalProperty));
	return path.join('.');
}

const byField = (a: FieldError, b: FieldError) =>
	a.field.localeCompare(b.field) || a.code.localeCompare(b.code);

/**
 * A validator for one source's settings. `stored` is the saved config: a
 * read-only field must keep its stored value.
 */
export function settingsValidator(
	schema: JsonSchema,
	stored: Config
): (config: unknown) => FieldError[] {
	const check = ajv().compile(editorSchema(schema));
	const props = (schema.properties ?? {}) as Record<string, JsonSchema>;
	const readOnly = Object.keys(props).filter((name) => props[name].readOnly === true);
	const secret = Object.keys(props).filter((name) => props[name].secret === true);

	return (config) => {
		if (!config || typeof config !== 'object' || Array.isArray(config)) {
			return [{ field: '', code: 'type' }];
		}
		const doc = config as Config;
		const errors: FieldError[] = [];
		for (const name of secret) {
			if (name in doc) errors.push({ field: name, code: 'secret_in_config' });
		}
		for (const name of readOnly) {
			if (name in doc && JSON.stringify(doc[name]) !== JSON.stringify(stored[name])) {
				errors.push({ field: name, code: 'read_only' });
			}
		}
		if (errors.length) return errors.sort(byField);
		if (!check(doc)) {
			for (const e of check.errors ?? []) errors.push({ field: fieldOf(e), code: e.keyword });
		}
		return errors.sort(byField);
	};
}

const MESSAGES: Record<string, string> = {
	type: 'has the wrong type.',
	required: 'is required.',
	additionalProperties: 'is not a setting of this source.',
	enum: 'is not one of the allowed values.',
	format: 'is not in the expected format.',
	minimum: 'is too small.',
	maximum: 'is too large.',
	minLength: 'is too short.',
	maxLength: 'is too long.',
	pattern: 'is not in the expected format.',
	read_only: 'cannot be changed. Add a new source instead.',
	secret_in_config: 'is a secret. Set it in the form, not in the JSON.',
	not_a_secret: 'is not a secret field.'
};

/** A sentence for one error, e.g. "full_text has the wrong type." */
export function errorText(error: FieldError, labels: Record<string, string> = {}): string {
	const name = labels[error.field] ?? (error.field || 'The settings');
	return `${name} ${MESSAGES[error.code] ?? 'is not valid.'}`;
}
