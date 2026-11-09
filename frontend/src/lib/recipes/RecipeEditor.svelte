<script lang="ts">
	import { enhance } from '$app/forms';
	import { invalidateAll } from '$app/navigation';
	import type { Recipe, RecipeDraft, RecipeIssue } from './recipe';
	import { RECIPE_FIELDS, hostOf, issueFor, recipeText } from './recipe';
	import type { RecipeDesk } from './live.svelte';

	let {
		recipe = null,
		draft = null,
		issues = [],
		notice = null,
		isNew = false,
		desk
	}: {
		recipe?: Recipe | null;
		draft?: RecipeDraft | null;
		issues?: RecipeIssue[];
		notice?: string | null;
		isNew?: boolean;
		desk: RecipeDesk;
	} = $props();

	const config = $derived(desk.config);
	// svelte-ignore state_referenced_locally
	let recipeName = $state(draft?.name ?? recipe?.name ?? '');
	const editorMode = $derived(draft?.mode ?? 'fields');
	const jsonText = $derived(draft?.json ?? recipeText(recipe));
	// The editor is keyed by recipe, so the draft's mode is the right starting state.
	// svelte-ignore state_referenced_locally
	let jsonOpen = $state(editorMode === 'json');
	const host = $derived(recipe ? hostOf(recipe) : 'A page you have not read yet');
	let saving = $state(false);
	let installing = $state(false);
	let removing = $state(false);

	const saveIssue = $derived(issueFor(issues, 'recipe') ?? issueFor(issues, 'fields'));
	const nameIssue = $derived(issueFor(issues, 'name'));
	const urlIssue = $derived(issueFor(issues, 'url'));
	const itemsIssue = $derived(issueFor(issues, 'items'));

	function selectorInvalid(key: string): boolean {
		return Boolean(issueFor(issues, `field_${key}_selector`));
	}

	function included(key: string): boolean {
		return key in config.fields;
	}

	/** Reading the page is the live path; without JavaScript the form action does it. */
	function readPage(): void {
		void desk.read();
	}
</script>

<article class="recipe-card" aria-labelledby="recipe-title">
	<span class="card-tab" aria-hidden="true">{isNew ? 'New recipe' : 'Saved recipe'}</span>
	{#if notice}
		<p class="stamp" role="status">{notice}</p>
	{/if}

	<header class="card-head">
		<div class="card-title">
			<p class="kicker">{isNew ? 'Write a recipe' : host}</p>
			<h2 id="recipe-title">{isNew ? 'Untitled recipe' : (recipe?.name ?? recipeName)}</h2>
			<p class="card-note">
				{isNew
					? 'Point at the list, then at the fields inside one story.'
					: `Reads ${Object.keys(config.fields).length} ${Object.keys(config.fields).length === 1 ? 'field' : 'fields'} from ${host}.`}
			</p>
		</div>
		<div class="card-actions">
			<button
				class="preview-btn"
				type="submit"
				form="recipe-form"
				formaction="?/preview"
				name="editor_mode"
				value={jsonOpen ? 'json' : 'fields'}
				disabled={desk.reading || saving}
				onclick={readPage}
			>
				{desk.reading ? 'Reading…' : desk.token ? 'Read again' : 'Read the page'}
			</button>
			{#if recipe && !isNew}
				<form
					method="POST"
					action="?/install"
					use:enhance={() => {
						installing = true;
						return async ({ update }) => {
							try {
								await update();
							} finally {
								installing = false;
							}
						};
					}}
				>
					<input type="hidden" name="id" value={recipe.id} />
					<button class="install" disabled={installing}>
						{installing ? 'Adding…' : 'Add to my paper'}
					</button>
				</form>
				<details class="remove">
					<summary aria-label="Remove recipe">Remove</summary>
					<form
						method="POST"
						action="?/delete"
						class="remove-panel"
						use:enhance={() => {
							removing = true;
							return async ({ update }) => {
								try {
									await update();
								} finally {
									removing = false;
								}
							};
						}}
					>
						<input type="hidden" name="id" value={recipe.id} />
						<p>Remove <strong>{recipe.name}</strong> from the box? Sources already using it keep reading.</p>
						<button class="danger" disabled={removing}>{removing ? 'Removing…' : 'Remove recipe'}</button>
					</form>
				</details>
			{/if}
		</div>
	</header>

	<form
		id="recipe-form"
		method="POST"
		action="?/save"
		novalidate
		use:enhance={({ cancel, submitter }) => {
			// "Read the page" is a live read when JavaScript is here. The form
			// action stays for the case where it is not.
			if (submitter?.getAttribute('formaction')?.includes('/preview')) {
				cancel();
				void desk.read();
				return;
			}
			saving = true;
			return async ({ update }) => {
				try {
					await update();
					// A save that keeps the same URL would otherwise leave the index
					// showing the old name beside the new one.
					await invalidateAll();
				} finally {
					saving = false;
				}
			};
		}}
	>
		<input type="hidden" name="id" value={recipe?.id ?? ''} />

		<section class="card-section" aria-labelledby="page-heading">
			<div class="section-head">
				<h3 id="page-heading">The page</h3>
				<p>Where the stories live.</p>
			</div>
			<div class="page-grid">
				<label class="field wide">
					<span>Page address</span>
					<input
						name="url"
						type="url"
						required
						autocomplete="off"
						placeholder="https://example.com/news"
						value={config.url}
						oninput={(event) => {
							desk.setPage({ url: event.currentTarget.value });
						}}
						onkeydown={(event) => {
							// Enter here means "read this page", not "save the recipe".
							if (event.key === 'Enter') {
								event.preventDefault();
								readPage();
							}
						}}
						aria-invalid={urlIssue ? 'true' : undefined}
						aria-describedby={urlIssue ? 'url-error' : undefined}
					/>
					{#if urlIssue}<em id="url-error" class="issue">{urlIssue}</em>{/if}
				</label>
				<label class="field">
					<span>Repeated item</span>
					<input
						name="items"
						required
						autocomplete="off"
						placeholder="article"
						value={config.items}
						oninput={(event) => {
							desk.setPage({ items: event.currentTarget.value });
							desk.changed();
						}}
						aria-invalid={itemsIssue ? 'true' : undefined}
						aria-describedby={itemsIssue ? 'items-error' : undefined}
					/>
					{#if itemsIssue}<em id="items-error" class="issue">{itemsIssue}</em>{/if}
				</label>
				<label class="field">
					<span>Read as</span>
					<select
						name="mode"
						value={config.mode ?? 'http'}
						onchange={(event) => {
							desk.setPage({ mode: event.currentTarget.value === 'render' ? 'render' : 'http' });
							void desk.read();
						}}
					>
						<option value="http">Plain HTTP</option>
						<option value="render">Rendered page</option>
					</select>
				</label>
				<label class="field limit">
					<span>Items at most</span>
					<input
						name="limit"
						type="number"
						min="1"
						max="200"
						value={config.limit ?? 50}
						oninput={(event) => {
							desk.setPage({ limit: Number(event.currentTarget.value) || 50 });
							desk.changed();
						}}
					/>
				</label>
			</div>
		</section>

		<section class="card-section ingredients" aria-labelledby="fields-heading">
			<div class="section-head">
				<h3 id="fields-heading">The ingredients</h3>
				<p>One selector for each part of a story. Blank fields stay out.</p>
			</div>
			<div class="field-head" aria-hidden="true">
				<span></span>
				<span>Field</span>
				<span>Selector</span>
				<span>Attribute</span>
			</div>
			{#each RECIPE_FIELDS as definition (definition.key)}
				{@const field = config.fields[definition.key]}
				{@const present = included(definition.key)}
				{@const verdict = desk.fieldStatus[definition.key]}
				<div
					class="ingredient"
					class:muted={!present}
					class:reads={Boolean(verdict && verdict.matched)}
					data-field={definition.key}
				>
					<div class="include">
						{#if definition.required}
							<span class="required-mark" role="img" aria-label="Required">✓</span>
							<input type="hidden" name={`field_${definition.key}_required`} value="true" />
						{:else}
							<input
								type="checkbox"
								name={`field_${definition.key}_present`}
								checked={present}
								aria-label={`Include ${definition.label}`}
								onchange={(event) => {
									desk.toggleField(definition.key, event.currentTarget.checked);
									desk.changed();
								}}
							/>
							<input
								type="hidden"
								name={`field_${definition.key}_required`}
								value={field?.required === true ? 'true' : 'false'}
							/>
						{/if}
					</div>
					<div class="ingredient-name">
						<span class="ingredient-label">
							<strong>{definition.label}</strong>
							{#if verdict && present}
								<span
									class="reads-badge"
									class:whole={verdict.matched === verdict.total && verdict.total > 0}
									class:none={verdict.matched === 0 && verdict.total > 0}
									title={`Reads ${verdict.matched} of ${verdict.total} stories`}
								>
									{verdict.matched}<span>/{verdict.total}</span>
								</span>
							{/if}
						</span>
						<span>{definition.hint}</span>
					</div>
					<label class="ingredient-control">
						<span class="mobile-label">Selector</span>
						<span class="sr-only">{definition.label} selector</span>
						<input
							name={`field_${definition.key}_selector`}
							autocomplete="off"
							placeholder={definition.placeholder}
							value={field?.selector ?? ''}
							oninput={(event) => {
								desk.setField(definition.key, { selector: event.currentTarget.value });
								desk.changed();
							}}
							aria-invalid={selectorInvalid(definition.key) ? 'true' : undefined}
						/>
					</label>
					{#if definition.attr}
						<label class="ingredient-control attr">
							<span class="mobile-label">Attribute</span>
							<span class="sr-only">{definition.label} attribute</span>
							<input
								name={`field_${definition.key}_attr`}
								autocomplete="off"
								placeholder={definition.attr}
								value={field?.attr ?? ''}
								oninput={(event) => {
									desk.setField(definition.key, { attr: event.currentTarget.value });
									desk.changed();
								}}
							/>
						</label>
					{:else}
						<span class="no-attr" aria-hidden="true"></span>
					{/if}
					{#if definition.html}
						<label class="html-toggle">
							<input
								type="checkbox"
								name={`field_${definition.key}_html`}
								checked={field?.html === true}
								onchange={(event) => {
									desk.setField(definition.key, { html: event.currentTarget.checked });
									desk.changed();
								}}
							/>
							Keep HTML
						</label>
					{/if}
					{#if selectorInvalid(definition.key)}
						<em class="issue ingredient-issue">{issueFor(issues, `field_${definition.key}_selector`)}</em>
					{/if}
				</div>
			{/each}
		</section>

		<details class="advanced" bind:open={jsonOpen}>
			<summary>Advanced: edit the document as JSON</summary>
			<div class="json-wrap">
				<label for="recipe-json">The recipe the API receives</label>
				<textarea id="recipe-json" name="recipe_json" rows="16" spellcheck="false">{jsonText}</textarea>
				<p>Use this when a field needs a shape the card does not show.</p>
				<button class="json-save" name="editor_mode" value="json" disabled={saving}>
					Save JSON
				</button>
			</div>
		</details>

		<footer class="card-foot">
			<div class="name-field">
				<label for="recipe-name">Name this recipe</label>
				<input
					id="recipe-name"
					name="name"
					required
					maxlength="80"
					autocomplete="off"
					placeholder="The Verge, news list"
					bind:value={recipeName}
					aria-invalid={nameIssue ? 'true' : undefined}
					aria-describedby={nameIssue ? 'name-error' : undefined}
				/>
				{#if nameIssue}<em id="name-error" class="issue">{nameIssue}</em>{/if}
			</div>
			<div class="save-side">
				{#if saveIssue}<p class="issue save-issue" role="alert">{saveIssue}</p>{/if}
				{#if issues.length && !saveIssue}
					<p class="issue save-issue" role="alert">Fix the mark{issues.length === 1 ? '' : 's'} above, then save.</p>
				{/if}
				<button
					class="preview-btn footer-preview"
					type="submit"
					formaction="?/preview"
					name="editor_mode"
					value={jsonOpen ? 'json' : 'fields'}
					disabled={desk.reading || saving}
					onclick={readPage}
				>
					{desk.reading ? 'Reading…' : 'Read again'}
				</button>
				<button class="save" name="editor_mode" value={jsonOpen ? 'json' : 'fields'} disabled={saving}>
					{saving ? 'Saving…' : 'Save recipe'}
				</button>
			</div>
		</footer>
	</form>
</article>

<style>
	.recipe-card {
		--card-paper: #fdf8ec;
		--card-ink: #241a12;
		--card-soft: #5a493b;
		--card-rule: #cdbb9e;
		--card-green: #2c4a3b;
		--card-red: #9f3f2f;
		position: relative;
		padding: 38px clamp(20px, 4vw, 42px) 28px;
		background:
			linear-gradient(180deg, #fffdf6 0%, var(--card-paper) 38%, #f8efdd 100%);
		border: 1px solid var(--card-rule);
		border-radius: 3px;
		box-shadow:
			0 1px 0 #fff inset,
			0 24px 48px -38px #241a12,
			0 4px 12px -10px #241a12;
		color: var(--card-ink);
		font-family: 'Source Serif 4', Georgia, serif;
	}
	.recipe-card::after {
		position: absolute;
		inset: 9px;
		border: 1px solid color-mix(in srgb, var(--card-rule) 55%, transparent);
		content: '';
		pointer-events: none;
	}
	.card-tab {
		position: absolute;
		top: -13px;
		left: 30px;
		z-index: 2;
		padding: 4px 14px 5px;
		border-radius: 4px 4px 0 0;
		background: var(--card-green);
		color: #f7f0df;
		font: 600 9px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.stamp {
		position: absolute;
		top: 16px;
		right: 18px;
		z-index: 3;
		margin: 0;
		padding: 6px 10px 5px;
		border: 2px solid var(--card-green);
		border-radius: 2px;
		color: var(--card-green);
		font: 700 9px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		rotate: 3deg;
		background: #fdf8ecdd;
		animation: stamp-in 280ms cubic-bezier(0.23, 1, 0.32, 1) both;
	}
	.card-head {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 20px;
		padding-bottom: 18px;
		border-bottom: 2px solid var(--card-ink);
	}
	.card-title {
		min-width: 0;
	}
	.kicker {
		margin: 0 0 7px;
		color: var(--card-green);
		font: 700 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	h2 {
		margin: 0;
		font: 800 clamp(28px, 4vw, 38px) / 1.02 'Playfair Display', Georgia, serif;
		letter-spacing: -0.015em;
		overflow-wrap: anywhere;
	}
	.card-note {
		max-width: 34rem;
		margin: 8px 0 0;
		color: var(--card-soft);
		font-size: 14px;
		line-height: 1.45;
	}
	.card-actions {
		display: flex;
		flex: none;
		flex-wrap: wrap;
		align-items: center;
		justify-content: flex-end;
		gap: 10px 12px;
		padding-top: 3px;
	}
	.card-actions form {
		display: inline;
	}
	.preview-btn,
	.install,
	.save,
	.json-save,
	.danger {
		cursor: pointer;
		border: 1.5px solid var(--card-green);
		border-radius: 4px;
		background: var(--card-green);
		color: #f8f1e2;
		padding: 10px 13px;
		font: 600 9.5px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		transition:
			background-color 160ms ease-out,
			color 160ms ease-out,
			transform 160ms ease-out;
	}
	.preview-btn {
		border-color: var(--card-green);
		background: transparent;
		color: var(--card-green);
	}
	.preview-btn:hover {
		background: #e3ebdf;
	}
	.install:hover,
	.save:hover,
	.json-save:hover {
		background: #1f372c;
	}
	.install:active,
	.save:active,
	.json-save:active,
	.danger:active {
		transform: scale(0.97);
	}
	.preview-btn:disabled,
	.install:disabled,
	.save:disabled,
	.json-save:disabled,
	.danger:disabled {
		cursor: default;
		opacity: 0.55;
	}
	.remove {
		position: relative;
	}
	.remove > summary {
		cursor: pointer;
		list-style: none;
		color: var(--card-red);
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		text-decoration: underline;
		text-underline-offset: 4px;
	}
	.remove > summary::-webkit-details-marker {
		display: none;
	}
	.remove-panel {
		position: absolute;
		top: calc(100% + 10px);
		right: 0;
		z-index: 5;
		width: min(19rem, 74vw);
		padding: 15px;
		border: 1px solid var(--card-ink);
		border-radius: 4px;
		background: #fffaf0;
		box-shadow: 0 18px 30px -18px #241a12c0;
	}
	.remove-panel p {
		margin: 0 0 12px;
		font-size: 13px;
		line-height: 1.4;
	}
	.danger {
		border-color: var(--card-red);
		background: var(--card-red);
	}
	.card-section {
		padding: 20px 0 4px;
	}
	.section-head {
		display: flex;
		align-items: baseline;
		gap: 12px;
		margin-bottom: 14px;
	}
	.section-head h3 {
		margin: 0;
		font: 700 20px/1.1 'Playfair Display', Georgia, serif;
	}
	.section-head p {
		margin: 0;
		color: var(--card-soft);
		font-size: 13px;
		font-style: italic;
	}
	.page-grid {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 0.9fr) minmax(0, 0.7fr) 7.5rem;
		gap: 15px 18px;
		align-items: start;
	}
	.field {
		display: flex;
		flex-direction: column;
		gap: 5px;
		min-width: 0;
	}
	.field.wide {
		grid-column: span 2;
	}
	.field > span,
	.name-field label,
	.json-wrap > label {
		color: var(--card-soft);
		font: 600 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.field input,
	.field select,
	.ingredient input,
	.name-field input,
	.json-wrap textarea {
		width: 100%;
		box-sizing: border-box;
		border: 0;
		border-bottom: 1px solid var(--card-rule);
		border-radius: 0;
		background: transparent;
		padding: 7px 0;
		color: var(--card-ink);
		font: 15px 'Source Serif 4', Georgia, serif;
		outline: none;
		transition:
			border-color 160ms ease-out,
			box-shadow 160ms ease-out;
	}
	.field select {
		cursor: pointer;
	}
	.field input::placeholder,
	.ingredient input::placeholder,
	.name-field input::placeholder {
		color: #8b7966;
		font-style: italic;
	}
	.field input:focus,
	.field select:focus,
	.ingredient input:focus,
	.name-field input:focus,
	.json-wrap textarea:focus {
		border-bottom-color: var(--card-green);
		box-shadow: 0 1px 0 var(--card-green);
	}
	.field input[aria-invalid='true'],
	.ingredient input[aria-invalid='true'],
	.name-field input[aria-invalid='true'] {
		border-bottom-color: var(--card-red);
	}
	.issue {
		margin: 4px 0 0;
		color: var(--card-red);
		font: 600 11px/1.35 'Inter', system-ui, sans-serif;
	}
	.ingredients {
		margin-top: 4px;
		padding-top: 20px;
		border-top: 1px solid var(--card-rule);
	}
	.field-head {
		display: grid;
		grid-template-columns: 24px minmax(9rem, 0.8fr) minmax(10rem, 1.2fr) minmax(8rem, 0.7fr);
		gap: 10px;
		padding: 0 0 6px;
		color: #8b7966;
		font: 600 8.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.13em;
		text-transform: uppercase;
	}
	.ingredient {
		display: grid;
		grid-template-columns: 24px minmax(9rem, 0.8fr) minmax(10rem, 1.2fr) minmax(8rem, 0.7fr);
		gap: 0 10px;
		align-items: center;
		padding: 9px 0;
		border-bottom: 1px dashed #d8c7aa;
		transition:
			opacity 180ms ease-out,
			background-color 180ms ease-out;
	}
	.ingredient:hover {
		background: #fffdf733;
	}
	.ingredient.muted {
		opacity: 0.52;
	}
	.ingredient.muted:focus-within,
	.ingredient.muted:hover {
		opacity: 0.9;
	}
	.include {
		display: grid;
		place-items: center;
	}
	.include input {
		width: 14px;
		height: 14px;
		accent-color: var(--card-green);
	}
	.required-mark {
		display: grid;
		place-items: center;
		width: 14px;
		height: 14px;
		border-radius: 50%;
		background: var(--card-green);
		color: #f8f1e2;
		font: 700 9px/1 'Inter', system-ui, sans-serif;
	}
	.no-attr {
		display: block;
	}
	.ingredient-name {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.ingredient-label {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 8px;
	}
	.reads-badge {
		font: 600 10.5px/1.2 'Inter', system-ui, sans-serif;
		font-variant-numeric: tabular-nums;
		color: var(--card-ochre, #8b6a2a);
		letter-spacing: 0.01em;
		white-space: nowrap;
	}
	.reads-badge span {
		font-weight: 400;
		opacity: 0.6;
	}
	.reads-badge.whole {
		color: var(--card-green);
	}
	.reads-badge.none {
		color: var(--card-red);
	}
	.ingredient.reads .ingredient-name strong {
		color: var(--card-green);
	}
	.ingredient-name strong {
		font-size: 14px;
		line-height: 1.2;
	}
	.ingredient-name span {
		color: var(--card-soft);
		font-size: 11.5px;
		line-height: 1.35;
	}
	.ingredient-control {
		min-width: 0;
	}
	.mobile-label {
		display: none;
	}
	.ingredient-control input {
		font-size: 13.5px;
		font-family: ui-monospace, 'SFMono-Regular', Menlo, monospace;
	}
	.attr input::placeholder {
		color: #a08f7b;
		font-family: 'Source Serif 4', Georgia, serif;
	}
	.html-toggle {
		display: flex;
		grid-column: 3 / -1;
		gap: 6px;
		align-items: center;
		margin-top: 1px;
		color: var(--card-soft);
		font: 600 9px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.1em;
		text-transform: uppercase;
	}
	.html-toggle input {
		width: 13px;
		height: 13px;
		accent-color: var(--card-green);
	}
	.ingredient-issue {
		grid-column: 3 / -1;
	}
	.advanced {
		margin-top: 16px;
		border-top: 1px solid var(--card-rule);
		padding-top: 12px;
	}
	.advanced > summary {
		cursor: pointer;
		color: var(--card-soft);
		font: 600 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		list-style: none;
	}
	.advanced > summary::-webkit-details-marker {
		display: none;
	}
	.advanced > summary::before {
		display: inline-block;
		margin-right: 7px;
		content: '+';
		transition: rotate 180ms ease-out;
	}
	.advanced[open] > summary::before {
		rotate: 45deg;
	}
	.json-wrap {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding: 12px 0 4px;
	}
	.json-wrap textarea {
		min-height: 13rem;
		border: 1px solid var(--card-rule);
		padding: 12px;
		background: #f6edd9;
		font: 12px/1.6 ui-monospace, 'SFMono-Regular', Menlo, monospace;
		resize: vertical;
	}
	.json-wrap p {
		margin: 0;
		color: var(--card-soft);
		font-size: 12px;
		font-style: italic;
	}
	.json-save {
		align-self: flex-start;
	}
	.card-foot {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 18px;
		margin-top: 22px;
		padding-top: 16px;
		border-top: 2px solid var(--card-ink);
	}
	.name-field {
		flex: 1;
		min-width: 0;
	}
	.name-field input {
		font-size: 18px;
	}
	.save-side {
		display: flex;
		flex: none;
		align-items: center;
		gap: 12px;
	}
	.save-issue {
		max-width: 18rem;
		margin: 0;
		text-align: right;
	}
	.save {
		padding: 13px 17px;
	}
	.footer-preview {
		padding: 12px 14px;
	}
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
	@keyframes stamp-in {
		from {
			opacity: 0;
			scale: 1.25;
		}
	}
	@media (max-width: 860px) {
		.mobile-label {
			display: block;
			margin-bottom: 1px;
			color: #8b7966;
			font: 600 8.5px/1.2 'Inter', system-ui, sans-serif;
			letter-spacing: 0.12em;
			text-transform: uppercase;
		}
		.ingredient.muted .mobile-label {
			display: none;
		}
		.section-head {
			flex-direction: column;
			gap: 3px;
		}
		.page-grid {
			grid-template-columns: 1fr 1fr;
		}
		.field.wide {
			grid-column: 1 / -1;
		}
		.field-head {
			display: none;
		}
		.ingredient {
			grid-template-columns: 24px minmax(0, 1fr);
			gap: 4px 10px;
			padding: 11px 0;
		}
		.ingredient-name {
			grid-column: 2;
		}
		.ingredient-control {
			grid-column: 2;
		}
		.html-toggle,
		.ingredient-issue {
			grid-column: 2;
		}
	}
	@media (max-width: 640px) {
		.recipe-card {
			padding: 32px 18px 22px;
		}
		.card-head,
		.card-foot {
			flex-direction: column;
			align-items: stretch;
		}
		.card-actions {
			justify-content: space-between;
		}
		.card-note {
			font-size: 13px;
		}
		.page-grid {
			grid-template-columns: 1fr;
		}
		.field.wide {
			grid-column: auto;
		}
		.save-side {
			justify-content: space-between;
		}
		.save-issue {
			text-align: left;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.stamp {
			animation: none;
		}
		.install,
		.save,
		.json-save,
		.danger,
		.advanced > summary::before {
			transition: none;
		}
	}
	.recipe-card :global(:focus-visible) {
		outline: 2px solid var(--card-red);
		outline-offset: 3px;
	}
</style>
