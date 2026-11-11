<script lang="ts">
	/**
	 * The recipe box: the reader's saved web recipes, and the workspace where one
	 * is written. The route supplies the saved list and the form results; the
	 * workspace owns the live desk.
	 */
	import RecipeWorkspace from '../../lib/recipes/RecipeWorkspace.svelte';
	import { fieldCount, fieldSummary, hostOf, modeLabel } from '../../lib/recipes/recipe';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const actionId = $derived(
		form && 'id' in form && typeof form.id === 'string' && form.id ? form.id : null
	);
	const saveResult = $derived(form?.action === 'save' ? form : null);
	const previewResult = $derived(form?.action === 'preview' ? form : null);
	const draftIsNew = $derived(Boolean((saveResult || previewResult) && !actionId));
	const selectedId = $derived(actionId ?? (draftIsNew ? null : data.selectedId));
	const selected = $derived(data.recipes.find((recipe) => recipe.id === selectedId) ?? null);
	const isNew = $derived(data.isNew || draftIsNew);
	const editorKey = $derived(
		`${selected?.id ?? 'new'}:${saveResult ? 'saved' : previewResult ? 'preview' : 'idle'}`
	);
	const installError = $derived(
		form?.action === 'install' && 'message' in form ? form.message : null
	);
	const deleteError = $derived(
		form?.action === 'delete' && 'message' in form ? form.message : null
	);
	const notice = $derived(data.notice);
	const tabCount = $derived(data.recipes.length);
</script>

<svelte:head>
	<title>The Recipe Box · The Daily Tea</title>
</svelte:head>

<main class="recipe-desk font-serif">
	<div class="recipe-wrap">
		<header class="workbar">
			<a class="back" href="/sources"><span aria-hidden="true">←</span> My sources</a>
			<div class="workbar-title">
				<p class="eyebrow">Reading instructions</p>
				<h1>The Recipe Box</h1>
			</div>

			{#if data.recipes.length > 1}
				<form class="picker" method="GET" action="/recipes">
					<label class="sr-only" for="recipe-picker">Open a saved recipe</label>
					<select id="recipe-picker" name="recipe">
						{#each data.recipes as recipe (recipe.id)}
							<option value={recipe.id} selected={recipe.id === selectedId}>
								{recipe.name}
							</option>
						{/each}
					</select>
					<button type="submit" class="open">Open</button>
				</form>
			{:else if data.recipes.length === 1}
				<p class="one-recipe">{data.recipes[0].name}</p>
			{/if}

			<a class="new-recipe" href="/recipes?new=1">
				{#if tabCount}Write a new recipe{:else}Write a recipe{/if}
			</a>
		</header>

		{#if notice}
			<p class="notice" role="status">{notice}</p>
		{/if}
		{#if data.error}
			<p class="banner" role="alert">{data.error}</p>
		{/if}
		{#if installError}
			<p class="banner" role="alert">{installError}</p>
		{/if}
		{#if deleteError}
			<p class="banner" role="alert">{deleteError}</p>
		{/if}

		{#if selected || isNew}
			{#key editorKey}
				<RecipeWorkspace
					recipe={selected}
					draft={saveResult?.draft ?? previewResult?.draft ?? null}
					issues={saveResult?.issues ?? previewResult?.issues ?? []}
					preview={previewResult?.preview ?? null}
					previewError={previewResult?.previewError ?? null}
					{notice}
					{isNew}
				/>
			{/key}

			{#if data.recipes.length}
				<section class="shelf" aria-labelledby="shelf-heading">
					<h2 id="shelf-heading">In the box</h2>
					<ul>
						{#each data.recipes as recipe (recipe.id)}
							<li>
								<a
									class="shelf-item"
									class:current={recipe.id === selectedId}
									href={`/recipes?recipe=${recipe.id}`}
									aria-current={recipe.id === selectedId ? 'page' : undefined}
								>
									<span class="shelf-name">{recipe.name}</span>
									<span class="shelf-where">{hostOf(recipe)}</span>
									<span class="shelf-meta">
										{fieldCount(recipe)} {fieldCount(recipe) === 1 ? 'field' : 'fields'},{' '}
										{modeLabel(recipe)}
									</span>
									<span class="shelf-fields">{fieldSummary(recipe)}</span>
								</a>
							</li>
						{/each}
					</ul>
				</section>
			{/if}
		{:else}
			<div class="empty-card">
				<div class="empty-tab" aria-hidden="true">Recipe box</div>
				<div class="empty-body">
					<p class="empty-kicker">Nothing filed yet</p>
					<h2>Teach the paper one page.</h2>
					<p>
						Paste the address and read the page once. It shows you the blocks that repeat:
						pick one, pick a headline, and the recipe is nearly written.
					</p>
					<a class="empty-action" href="/recipes?new=1">Write the first recipe</a>
					<ol class="empty-steps">
						<li><span>1</span>Paste the page.</li>
						<li><span>2</span>Pick one story from the list of blocks.</li>
						<li><span>3</span>Add it to your paper.</li>
					</ol>
					<p class="empty-note">
						Recipes are data, not code. They run through the same guarded fetch and scrape
						path as every other source, and nothing you preview is stored.
					</p>
				</div>
			</div>
		{/if}
	</div>
</main>

<style>
	.recipe-desk {
		--desk-paper: #eee4d3;
		--desk-ink: #2a1a10;
		--desk-soft: #5c4a3d;
		--desk-rule: #c9b89a;
		--desk-green: #2c4a3b;
		--desk-red: #9f3f2f;
		min-height: 100dvh;
		padding: 1.75rem 1.5rem 4rem;
		background:
			radial-gradient(circle at 18% 0%, #f8f1e2 0, transparent 42%),
			repeating-linear-gradient(90deg, transparent 0 79px, #2c4a3b08 79px 80px),
			var(--desk-paper);
		color: var(--desk-ink);
	}
	.recipe-wrap {
		width: min(100%, 84rem);
		margin: 0 auto;
	}
	.workbar {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 12px 18px;
		padding-bottom: 14px;
		border-bottom: 2px solid var(--desk-ink);
	}
	.back {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		padding-bottom: 4px;
		color: var(--desk-soft);
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-decoration: none;
		text-transform: uppercase;
	}
	.back:hover {
		color: var(--desk-green);
	}
	.workbar-title {
		flex: 1 1 12rem;
	}
	.eyebrow {
		margin: 0 0 5px;
		color: var(--desk-green);
		font: 700 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	h1 {
		margin: 0;
		font: 800 clamp(28px, 3.4vw, 40px) / 1 'Playfair Display', Georgia, serif;
		letter-spacing: -0.02em;
	}
	.picker {
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.picker select {
		max-width: 15rem;
		padding: 8px 10px;
		border: 1px solid var(--desk-rule);
		border-radius: 3px;
		background: #fffdf7;
		color: var(--desk-ink);
		font: 400 13px/1.2 'Source Serif 4', Georgia, serif;
	}
	.open {
		padding: 8px 10px;
		border: 1px solid var(--desk-rule);
		border-radius: 3px;
		background: transparent;
		color: var(--desk-soft);
		font: 600 9.5px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		cursor: pointer;
	}
	.open:hover {
		border-color: var(--desk-green);
		color: var(--desk-green);
	}
	.one-recipe {
		margin: 0 0 6px;
		font: 400 14px/1.2 'Source Serif 4', Georgia, serif;
		font-style: italic;
		color: var(--desk-soft);
	}
	.new-recipe,
	.empty-action {
		display: inline-block;
		cursor: pointer;
		border: 1.5px solid var(--desk-green);
		border-radius: 3px;
		background: var(--desk-green);
		color: #f8f1e2;
		padding: 10px 13px;
		font: 600 9.5px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-decoration: none;
		text-transform: uppercase;
		transition:
			background-color 160ms ease-out,
			transform 160ms ease-out;
	}
	.new-recipe:hover,
	.empty-action:hover {
		background: #1f372c;
	}
	.new-recipe:active,
	.empty-action:active {
		transform: scale(0.97);
	}
	.notice,
	.banner {
		margin: 16px 0 0;
		padding: 10px 13px;
		border-radius: 3px;
		font: 600 12px/1.4 'Inter', system-ui, sans-serif;
	}
	.notice {
		border: 1px solid #9ab5a3;
		background: #e8f0e6;
		color: #24402f;
	}
	.banner {
		border: 1px solid #d29d90;
		background: #f7e9e4;
		color: var(--desk-red);
	}
	:global(.workspace) {
		margin-top: 22px;
	}
	.shelf {
		margin-top: 30px;
		padding-top: 14px;
		border-top: 1px solid var(--desk-rule);
	}
	.shelf h2 {
		margin: 0 0 8px;
		color: var(--desk-soft);
		font: 600 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}
	.shelf ul {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
		gap: 2px 18px;
		grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr));
	}
	.shelf-item {
		display: grid;
		grid-template-columns: 1fr auto;
		gap: 1px 10px;
		padding: 7px 9px;
		border-left: 2px solid transparent;
		text-decoration: none;
		color: inherit;
	}
	.shelf-item:hover {
		background: #f8f1e266;
	}
	.shelf-item.current {
		border-left-color: var(--desk-green);
		background: #2c4a3b0f;
	}
	.shelf-name {
		font: 600 14px/1.25 'Source Serif 4', Georgia, serif;
	}
	.shelf-where {
		grid-column: 1 / -1;
		color: var(--desk-soft);
		font: 400 11px/1.3 'Inter', system-ui, sans-serif;
	}
	.shelf-meta,
	.shelf-fields {
		grid-column: 1 / -1;
		color: color-mix(in srgb, var(--desk-soft) 80%, transparent);
		font: 400 10.5px/1.3 'Inter', system-ui, sans-serif;
	}
	.empty-card {
		position: relative;
		margin-top: 26px;
		padding: 34px clamp(20px, 4vw, 40px) 30px;
		border: 1px solid var(--desk-rule);
		border-radius: 3px;
		background: #fdf9ef;
		box-shadow: 0 18px 34px -32px #2a1a12;
	}
	.empty-tab {
		position: absolute;
		top: -13px;
		left: 28px;
		padding: 4px 14px 5px;
		border-radius: 4px 4px 0 0;
		background: var(--desk-green);
		color: #f7f0df;
		font: 600 9px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.empty-body {
		max-width: 34rem;
	}
	.empty-body h2 {
		margin: 0;
		font: 700 30px/1.1 'Playfair Display', Georgia, serif;
	}
	.empty-body p {
		margin: 10px 0 0;
		font-size: 15px;
		line-height: 1.55;
	}
	.empty-kicker {
		margin: 0 0 6px;
		color: var(--desk-green);
		font: 700 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.empty-action {
		margin-top: 16px;
	}
	.empty-steps {
		margin: 18px 0 0;
		padding: 0;
		list-style: none;
		display: grid;
		gap: 6px;
	}
	.empty-steps li {
		display: flex;
		align-items: baseline;
		gap: 9px;
		color: var(--desk-soft);
		font: 400 13px/1.4 'Source Serif 4', Georgia, serif;
	}
	.empty-steps span {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		width: 18px;
		height: 18px;
		border: 1px solid var(--desk-rule);
		border-radius: 50%;
		color: var(--desk-green);
		font: 600 9.5px/1 'Inter', system-ui, sans-serif;
		font-variant-numeric: tabular-nums;
	}
	.empty-note {
		margin-top: 16px;
		color: var(--desk-soft);
		font-size: 12.5px;
		font-style: italic;
	}
	@media (max-width: 720px) {
		.recipe-desk {
			padding: 1.25rem 1rem 3rem;
		}
		.workbar {
			align-items: flex-start;
		}
		.workbar-title {
			flex-basis: 100%;
			order: -1;
		}
		.new-recipe {
			margin-left: auto;
		}
	}
</style>
