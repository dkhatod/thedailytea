/**
 * The recipe box: the reader's saved web recipes and the one editor that
 * creates, changes, installs and removes them. The API stays the authority;
 * this route assembles the form into the same document the API validates.
 */
import { fail, redirect } from '@sveltejs/kit';
import { apiFetch, messageFor } from '../../lib/server/api';
import type { Recipe, RecipeDraft, RecipeIssue, RecipePreview } from '../../lib/recipes/recipe';
import {
	RECIPE_FIELDS,
	parseRecipe,
	recipeDocument,
	validateRecipe
} from '../../lib/recipes/recipe';
import type { Actions, PageServerLoad } from './$types';
function text(form: FormData, name: string): string {
	const value = form.get(name);
	return typeof value === 'string' ? value : '';
}

/** The document the structured fields describe. Blank optional fields are left out. */
function fromFields(form: FormData): Record<string, unknown> {
	const fields: Record<string, unknown> = {};
	for (const definition of RECIPE_FIELDS) {
		const present = definition.required || form.get(`field_${definition.key}_present`) === 'on';
		if (!present) continue;
		const selector = text(form, `field_${definition.key}_selector`).trim();
		if (!selector) continue;
		const attr = text(form, `field_${definition.key}_attr`).trim();
		fields[definition.key] = {
			selector,
			...(attr ? { attr } : {}),
			...(definition.html && form.get(`field_${definition.key}_html`) === 'on' ? { html: true } : {}),
			...(form.get(`field_${definition.key}_required`) === 'false' ? { required: false } : {})
		};
	}
	const limit = Number(text(form, 'limit') || '50');
	return {
		url: text(form, 'url').trim(),
		items: text(form, 'items').trim(),
		mode: text(form, 'mode') === 'render' ? 'render' : 'http',
		limit: Number.isInteger(limit) ? limit : 50,
		fields
	};
}

function draftFrom(form: FormData, document: unknown, mode: 'fields' | 'json'): RecipeDraft {
	return {
		name: text(form, 'name'),
		json: mode === 'json' ? text(form, 'recipe_json') : JSON.stringify(document, null, 2),
		mode
	};
}

function documentFrom(form: FormData): { document: unknown; draft: RecipeDraft; mode: 'fields' | 'json' } {
	const mode = text(form, 'editor_mode') === 'json' ? 'json' : 'fields';
	if (mode === 'json') {
		const parsed = parseRecipe(text(form, 'recipe_json'));
		return {
			document: parsed.ok ? parsed.value : null,
			draft: draftFrom(form, null, 'json'),
			mode
		};
	}
	const document = fromFields(form);
	return { document, draft: draftFrom(form, document, mode), mode };
}

function failSave(status: number, draft: RecipeDraft, issues: RecipeIssue[], id: string) {
	return fail(status, {
		action: 'save' as const,
		id,
		issues,
		draft
	});
}

function failPreview(
	status: number,
	draft: RecipeDraft,
	id: string,
	issues: RecipeIssue[] = [],
	previewError: string | null = null
) {
	return fail(status, {
		action: 'preview' as const,
		id,
		issues,
		previewError,
		draft
	});
}

export const load: PageServerLoad = async (event) => {
	if (!event.cookies.get('tdt_session')) redirect(303, '/login');
	const recipes = await apiFetch<Recipe[]>(event, '/v1/recipes');
	if (!recipes.ok && recipes.status === 401) redirect(303, '/login');
	const requestedId = event.url.searchParams.get('recipe');
	const newRecipe = event.url.searchParams.get('new') === '1';
	const firstId = recipes.ok ? (recipes.data[0]?.id ?? null) : null;
	return {
		recipes: recipes.ok ? recipes.data : [],
		selectedId: newRecipe ? null : (requestedId ?? firstId),
		isNew: newRecipe,
		error: recipes.ok ? null : messageFor(recipes.code),
		notice:
			event.url.searchParams.get('saved') === '1'
				? 'Saved. The next fetch uses this recipe.'
				: event.url.searchParams.get('installed') === '1'
					? 'Added to your paper. It will fetch before your next edition.'
					: event.url.searchParams.get('deleted') === '1'
						? 'Recipe removed. Sources already using it are unchanged.'
						: null
	};
};

export const actions: Actions = {
	save: async (event) => {
		const form = await event.request.formData();
		const { document, draft, mode } = documentFrom(form);
		const name = text(form, 'name').trim();
		const id = text(form, 'id');
		const issues = validateRecipe(name, document);
		if (issues.length) return failSave(422, draft, issues, id);
		const result = id
			? await apiFetch<Recipe>(event, `/v1/recipes/${id}`, {
					method: 'PATCH',
					body: { name, recipe: document as Record<string, unknown> }
				})
			: await apiFetch<Recipe>(event, '/v1/recipes', {
					method: 'POST',
					body: { name, recipe: document as Record<string, unknown> }
				});
		if (!result.ok) {
			const message =
				result.code === 'recipe_name_taken'
					? 'Another recipe already has that name.'
					: result.code === 'invalid_recipe'
						? 'The API could not read this recipe. Check the selectors and required fields.'
						: messageFor(result.code);
			return failSave(result.status >= 500 ? 502 : result.status, draft, [
				{ field: mode === 'json' ? 'recipe' : 'fields', message }
			], id);
		}
		redirect(303, `/recipes?recipe=${result.data.id}&saved=1&v=${Date.now()}`);
	},
	preview: async (event) => {
		const form = await event.request.formData();
		const { document, draft } = documentFrom(form);
		const name = text(form, 'name').trim();
		const id = text(form, 'id');
		const issues = validateRecipe(name, document);
		if (issues.length) return failPreview(422, draft, id, issues);
		const result = await apiFetch<RecipePreview>(event, '/v1/recipes/preview', {
			method: 'POST',
			body: { recipe: document as Record<string, unknown> }
		});
		if (!result.ok) {
			return failPreview(
				result.status >= 500 ? 502 : result.status,
				draft,
				id,
				[],
				result.code === 'preview_failed'
					? 'The page could not be read. Check the address, the item selector and the field selectors.'
					: messageFor(result.code)
			);
		}
		return { action: 'preview' as const, id, issues: [], preview: result.data, previewError: null, draft };
	},
	install: async (event) => {
		const form = await event.request.formData();
		const id = text(form, 'id');
		if (!id) {
			return fail(400, { action: 'install' as const, id, message: 'Choose a saved recipe first.' });
		}
		const result = await apiFetch<{ source_id: string }>(event, '/v1/sources', {
			method: 'POST',
			body: { type: 'recipe', recipe_id: id }
		});
		if (!result.ok) {
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'install' as const,
				id,
				message:
					result.code === 'invalid_recipe'
						? 'This recipe is no longer valid. Save it again.'
						: messageFor(result.code)
			});
		}
		redirect(303, `/recipes?recipe=${id}&installed=1&v=${Date.now()}`);
	},
	delete: async (event) => {
		const form = await event.request.formData();
		const id = text(form, 'id');
		if (!id) {
			return fail(400, { action: 'delete' as const, id, message: 'Choose a saved recipe first.' });
		}
		const result = await apiFetch<null>(event, `/v1/recipes/${id}`, { method: 'DELETE' });
		if (!result.ok) {
			return fail(result.status >= 500 ? 502 : result.status, {
				action: 'delete' as const,
				id,
				message: messageFor(result.code)
			});
		}
		redirect(303, '/recipes?deleted=1');
	}
};

