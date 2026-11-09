/**
 * A web recipe is data: a page, a repeated item, and one selector per field.
 * This module is the reader-facing shape and the checks the page can make
 * before the API sees the same recipe (the API remains the authority).
 */
import type { components } from '../api/generated/client';

type Schemas = components['schemas'];

export type Recipe = Schemas['RecipeOut'];

export interface RecipeField {
	selector: string;
	attr?: string | null;
	html?: boolean;
	required?: boolean;
}

export interface RecipeConfig {
	url: string;
	items: string;
	mode?: 'http' | 'render';
	limit?: number;
	fields: Record<string, RecipeField>;
}

export interface RecipeIssue {
	/** The form control the reader should look at, or `recipe` for the whole card. */
	field: string;
	message: string;
}

export interface RecipeDraft {
	name: string;
	json: string;
	mode: 'fields' | 'json';
}

export interface RecipePreviewItem {
	title: string;
	url: string;
	body_text: string;
	summary: string;
	author: string;
	published_at: string;
	image: string;
	found: Record<string, boolean>;
}

export interface RecipePreview {
	page_url: string;
	status: number;
	mode: 'http' | 'render';
	fetched_at: string;
	elapsed_ms: number;
	item_count: number;
	items: RecipePreviewItem[];
	fields: string[];
}

export interface FieldDefinition {
	key: string;
	label: string;
	hint: string;
	/** Title and URL are what make an item an item. */
	required: boolean;
	/** Only a field that carries markup can ask the host to keep it. */
	html?: boolean;
	attr?: string;
	placeholder: string;
}

/** The order is the reading order: identity, body, then the optional trim. */
export const RECIPE_FIELDS: FieldDefinition[] = [
	{
		key: 'title',
		label: 'Title',
		hint: 'The headline of one story.',
		required: true,
		placeholder: 'h2'
	},
	{
		key: 'url',
		label: 'Link',
		hint: 'The story’s own address.',
		required: true,
		attr: 'href',
		placeholder: 'a'
	},
	{
		key: 'body',
		label: 'Body',
		hint: 'The article, usually as HTML.',
		required: false,
		html: true,
		placeholder: '.article-body'
	},
	{
		key: 'summary',
		label: 'Summary',
		hint: 'A deck or standfirst.',
		required: false,
		placeholder: '.standfirst'
	},
	{
		key: 'published_at',
		label: 'Published',
		hint: 'A date or a `datetime` attribute.',
		required: false,
		attr: 'datetime',
		placeholder: 'time'
	},
	{
		key: 'author',
		label: 'Author',
		hint: 'The byline.',
		required: false,
		placeholder: '.byline'
	},
	{
		key: 'image',
		label: 'Image',
		hint: 'A cover image’s address.',
		required: false,
		attr: 'src',
		placeholder: 'img'
	},
	{
		key: 'external_id',
		label: 'Stable id',
		hint: 'Use when two stories share a link.',
		required: false,
		attr: 'data-id',
		placeholder: '[data-id]'
	}
];

const FIELD_KEYS = new Set(RECIPE_FIELDS.map((field) => field.key));

export function isRecipeConfig(value: unknown): value is RecipeConfig {
	if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
	const record = value as Record<string, unknown>;
	return (
		typeof record.url === 'string' &&
		typeof record.items === 'string' &&
		!!record.fields &&
		typeof record.fields === 'object' &&
		!Array.isArray(record.fields)
	);
}

/** The stored recipe, with the defaults the API fills in, ready for the form. */
export function configOf(recipe: Recipe | null | undefined): RecipeConfig {
	if (!recipe || !isRecipeConfig(recipe.recipe)) {
		return {
			url: '',
			items: 'article',
			mode: 'http',
			limit: 50,
			fields: {
				title: { selector: 'h2' },
				url: { selector: 'a', attr: 'href' }
			}
		};
	}
	const stored = recipe.recipe;
	const fields: Record<string, RecipeField> = {};
	for (const [key, raw] of Object.entries(stored.fields)) {
		if (!FIELD_KEYS.has(key) || !raw || typeof raw !== 'object') continue;
		const field = raw as unknown as Record<string, unknown>;
		if (typeof field.selector !== 'string') continue;
		fields[key] = {
			selector: field.selector,
			...(typeof field.attr === 'string' && field.attr ? { attr: field.attr } : {}),
			...(field.html === true ? { html: true } : {}),
			...(field.required === false ? { required: false } : {})
		};
	}
	return {
		url: stored.url,
		items: stored.items,
		mode: stored.mode === 'render' ? 'render' : 'http',
		limit: typeof stored.limit === 'number' ? stored.limit : 50,
		fields
	};
}

/** The exact document the API will validate. */
export function recipeDocument(config: RecipeConfig): Record<string, unknown> {
	const fields: Record<string, unknown> = {};
	for (const definition of RECIPE_FIELDS) {
		const field = config.fields[definition.key];
		if (!field?.selector?.trim()) continue;
		fields[definition.key] = {
			selector: field.selector.trim(),
			...(field.attr?.trim() ? { attr: field.attr.trim() } : {}),
			...(definition.html && field.html ? { html: true } : {}),
			...(field.required === false ? { required: false } : {})
		};
	}
	return {
		url: config.url.trim(),
		items: config.items.trim(),
		mode: config.mode === 'render' ? 'render' : 'http',
		limit: config.limit ?? 50,
		fields
	};
}

export function recipeText(recipe: Recipe | null | undefined): string {
	return JSON.stringify(recipeDocument(configOf(recipe)), null, 2);
}

/** A document that came back from a failed save, so the card keeps the draft. */
export function configFromDocument(value: unknown): RecipeConfig {
	if (!isRecipeConfig(value)) return configOf(null);
	return configOf({ recipe: value } as unknown as Recipe);
}

/** The structured card for a failed save, even when the JSON view held the error. */
export function configFromDraft(draft: RecipeDraft): RecipeConfig {
	const parsed = parseRecipe(draft.json);
	return parsed.ok ? configFromDocument(parsed.value) : configOf(null);
}

export function parseRecipe(text: string): { ok: true; value: unknown } | { ok: false; message: string } {
	try {
		return { ok: true, value: JSON.parse(text) };
	} catch {
		return { ok: false, message: 'The JSON is not valid. Check the commas and braces.' };
	}
}

export function validateRecipe(name: string, value: unknown): RecipeIssue[] {
	const issues: RecipeIssue[] = [];
	const cleanName = name.trim();
	if (!cleanName) issues.push({ field: 'name', message: 'Give the recipe a name.' });
	if (cleanName.length > 80) issues.push({ field: 'name', message: 'Keep the name under 80 characters.' });
	if (!value || typeof value !== 'object' || Array.isArray(value)) {
		return [{ field: 'recipe', message: 'The recipe must be one JSON object.' }];
	}
	const record = value as Record<string, unknown>;
	const url = typeof record.url === 'string' ? record.url.trim() : '';
	if (!url) {
		issues.push({ field: 'url', message: 'Paste the page this recipe reads.' });
	} else if (!/^https?:\/\//i.test(url)) {
		issues.push({ field: 'url', message: 'Use a full address starting with http:// or https://.' });
	}
	const items = typeof record.items === 'string' ? record.items.trim() : '';
	if (!items) issues.push({ field: 'items', message: 'Name the repeated element that wraps one story.' });
	if (record.mode !== undefined && record.mode !== 'http' && record.mode !== 'render') {
		issues.push({ field: 'mode', message: 'Choose HTTP or rendered.' });
	}
	if (
		record.limit !== undefined &&
		(typeof record.limit !== 'number' || !Number.isInteger(record.limit) || record.limit < 1 || record.limit > 200)
	) {
		issues.push({ field: 'limit', message: 'Keep the limit between 1 and 200.' });
	}
	const fields =
		record.fields && typeof record.fields === 'object' && !Array.isArray(record.fields)
			? (record.fields as Record<string, unknown>)
			: null;
	if (!fields || Object.keys(fields).length === 0) {
		issues.push({ field: 'fields', message: 'Add at least one field.' });
	} else {
		for (const required of ['title', 'url']) {
			const field = fields[required];
			if (!field || typeof field !== 'object' || typeof (field as RecipeField).selector !== 'string' || !(field as RecipeField).selector.trim()) {
				issues.push({ field: `field_${required}_selector`, message: `${required === 'url' ? 'Link' : 'Title'} needs a selector.` });
			}
		}
		for (const key of Object.keys(fields)) {
			if (!FIELD_KEYS.has(key)) {
				issues.push({ field: 'fields', message: `“${key}” is not a field a recipe can read.` });
				continue;
			}
			const field = fields[key];
			if (!field || typeof field !== 'object') {
				issues.push({ field: `field_${key}_selector`, message: 'Each field must be an object.' });
				continue;
			}
			const selector = (field as RecipeField).selector;
			if (typeof selector !== 'string' || !selector.trim()) {
				issues.push({ field: `field_${key}_selector`, message: 'Add a selector.' });
			}
		}
	}
	return issues;
}

export function hostOf(recipe: Recipe | null | undefined): string {
	return hostOfUrl(configOf(recipe).url) || 'Unsaved page';
}

export function hostOfUrl(url: string): string {
	try {
		return new URL(url).host.replace(/^www\./, '');
	} catch {
		return '';
	}
}

export function fieldCount(recipe: Recipe | null | undefined): number {
	return Object.keys(configOf(recipe).fields).length;
}

export function modeLabel(recipe: Recipe | null | undefined): string {
	return configOf(recipe).mode === 'render' ? 'Rendered page' : 'Plain HTTP';
}

/** A short, human list of what the recipe reads, for the card tab. */
export function fieldSummary(recipe: Recipe | null | undefined): string {
	const fields = Object.keys(configOf(recipe).fields);
	if (!fields.length) return 'No fields yet';
	return fields.slice(0, 3).join(' · ') + (fields.length > 3 ? ` +${fields.length - 3}` : '');
}

export function issueFor(issues: RecipeIssue[], field: string): string | undefined {
	return issues.find((issue) => issue.field === field)?.message;
}

/* --- The live desk (ADR-0069) -----------------------------------------------
 * A page is read once and then asked questions. These are the shapes the two
 * API routes answer with, and the words a surface uses to explain a suggestion.
 */

export interface SuggestionReason {
	code: 'repeated_blocks' | 'role_match';
	params: Record<string, number | string>;
}

/** A block on the page that repeats. */
export interface ItemCandidate {
	selector: string;
	count: number;
	sample: string;
	/** The selector leans on a class name the site generates; it may change. */
	fragile: boolean;
	reason: SuggestionReason;
}

/** One guess at where a field lives inside the repeated block. */
export interface FieldPick {
	key: string;
	selector: string;
	attr: string | null;
	html: boolean;
	sample: string;
	matched: number;
	sampled: number;
	/** The selector leans on a class name the site generates; it may change. */
	fragile: boolean;
	reason: SuggestionReason;
}

export interface PageOutline {
	items: ItemCandidate[];
	fields: Record<string, FieldPick[]>;
}

export interface FieldStatus {
	matched: number;
	total: number;
}

/** The answer to "what is on this page". */
export interface InspectedPage {
	token: string | null;
	live: boolean;
	page_url: string;
	status: number;
	mode: 'http' | 'render';
	fetched_at: string;
	elapsed_ms: number;
	bytes: number;
	items: ItemCandidate[];
}

/** The answer to "what does this recipe read on this page". */
export interface ProbedPage extends RecipePreview {
	token: string;
	page_item_count: number;
	field_status: Record<string, FieldStatus>;
	outline: PageOutline | null;
}

/** Why a block or a pick is offered, in a reader's words. */
export function reasonLine(reason: SuggestionReason): string {
	if (reason.code === 'repeated_blocks') {
		const count = Number(reason.params.count ?? 0);
		const chars = Number(reason.params.text_chars ?? 0);
		return `${count} ${count === 1 ? 'block' : 'blocks'}, about ${chars} characters each`;
	}
	const matched = Number(reason.params.matched ?? 0);
	const sampled = Number(reason.params.sampled ?? 0);
	return `reads ${matched} of ${sampled}`;
}

/** The failure a read or a probe reports, as one line a reader can act on. */
export function pageFailure(detail: string | null): string {
	const text = detail ?? '';
	if (text.includes('parse_error')) {
		return 'One selector is not valid CSS. The last field you changed is the likely one.';
	}
	if (text.includes('auth_required')) {
		return 'That page answered a wall. Try reading it as a rendered page.';
	}
	if (text.includes('not_found')) return 'That address answered “not found”.';
	if (text.includes('rate_limited')) return 'The site is refusing for now. Try again shortly.';
	if (text.includes('unreachable')) return 'The site did not answer. Check the address.';
	if (text.includes('refused')) return 'The site reached us and refused the request.';
	if (text.includes('render failed')) return 'The browser could not read that page.';
	return 'The page could not be read. Check the address and the item selector.';
}
