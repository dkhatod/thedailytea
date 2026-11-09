<script lang="ts">
	import RecipeEditor from '../../lib/recipes/RecipeEditor.svelte';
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
		<header class="desk-head">
			<a class="back" href="/sources"><span aria-hidden="true">←</span> My sources</a>
			<div class="title-row">
				<div>
					<p class="eyebrow">Reading instructions</p>
					<h1>The Recipe Box</h1>
				</div>
				<a class="new-recipe" href="/recipes?new=1">Write a recipe</a>
			</div>
			<p class="deck">
				A recipe tells your paper where a page keeps its stories. Point at the list, name the
				fields inside one story, and the paper can follow that page like any other source.
			</p>
			<p class="desk-note">
				Recipes are data, not code. They run through the same guarded fetch and scrape path as
				every other source.
			</p>
		</header>

		{#if notice}
			<p class="notice" role="status">{notice}</p>
		{/if}
		{#if data.error}
			<p class="banner" role="alert">{data.error}</p>
		{/if}

		<div class="box-grid">
			<aside class="drawer" aria-labelledby="saved-recipes">
				<div class="drawer-head">
					<h2 id="saved-recipes">Saved recipes</h2>
					<span>{tabCount}</span>
				</div>
				{#if data.recipes.length}
					<ul class="recipe-index">
						{#each data.recipes as recipe, index (recipe.id)}
							<li style={`--i:${index}`}>
								<a
									class="recipe-tab"
									class:current={recipe.id === selectedId}
									href={`/recipes?recipe=${recipe.id}`}
									aria-current={recipe.id === selectedId ? 'page' : undefined}
								>
									<span class="punch" aria-hidden="true"></span>
									<span class="tab-copy">
										<strong>{recipe.name}</strong>
										<span class="tab-host">{hostOf(recipe)}</span>
										<span class="tab-meta">
											{fieldCount(recipe)} {fieldCount(recipe) === 1 ? 'field' : 'fields'} ·
											{modeLabel(recipe)}
										</span>
										<span class="tab-fields">{fieldSummary(recipe)}</span>
									</span>
								</a>
							</li>
						{/each}
					</ul>
				{:else}
					<div class="drawer-empty">
						<p>The box is empty.</p>
						<a href="/recipes?new=1">Write the first recipe</a>
					</div>
				{/if}
				<p class="drawer-foot">
					One recipe can feed more than one source. Removing a recipe leaves its sources
					reading.
				</p>
			</aside>

			<section class="card-slot" aria-label={isNew ? 'New recipe' : 'Recipe editor'}>
				{#if installError}
					<p class="banner" role="alert">{installError}</p>
				{/if}
				{#if deleteError}
					<p class="banner" role="alert">{deleteError}</p>
				{/if}
				{#if selected || isNew}
					{#key editorKey}
						<RecipeEditor
							recipe={selected}
							draft={saveResult?.draft ?? previewResult?.draft ?? null}
							issues={saveResult?.issues ?? previewResult?.issues ?? []}
							preview={previewResult?.preview ?? null}
							previewError={previewResult?.previewError ?? null}
							{notice}
							{isNew}
						/>
					{/key}
				{:else}
					<div class="empty-card">
						<div class="empty-tab" aria-hidden="true">Recipe box</div>
						<div class="empty-body">
							<p class="empty-kicker">Nothing filed yet</p>
							<h2>Teach the paper one page.</h2>
							<p>
								Start with the page’s article list, then point at the headline and the
								link. The body and byline are optional, and a blank field stays out.
							</p>
							<a class="empty-action" href="/recipes?new=1">Write the first recipe</a>
							<ol class="empty-steps">
								<li><span>1</span>Paste the page.</li>
								<li><span>2</span>Point at one story.</li>
								<li><span>3</span>Add it to your paper.</li>
							</ol>
							<details class="empty-help">
								<summary>What makes a good recipe?</summary>
								<p>
									A repeated wrapper such as <code>article</code>, a title selector, and a
									link selector that carries <code>href</code>. If the page is built by
									JavaScript, choose <em>Rendered page</em>.
								</p>
							</details>
						</div>
					</div>
				{/if}
			</section>
		</div>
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
		padding: var(--masthead-space) 1.5rem 3.5rem;
		background:
			radial-gradient(circle at 18% 0%, #f8f1e2 0, transparent 42%),
			repeating-linear-gradient(90deg, transparent 0 79px, #2c4a3b08 79px 80px),
			var(--desk-paper);
		color: var(--desk-ink);
	}
	.recipe-wrap {
		width: min(100%, 74rem);
		margin: 0 auto;
	}
	.desk-head {
		padding-bottom: 20px;
		border-bottom: 2px solid var(--desk-ink);
	}
	.back {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--desk-soft);
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-decoration: none;
		text-transform: uppercase;
	}
	.back:hover {
		color: var(--desk-green);
	}
	.title-row {
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 18px;
		margin-top: 14px;
	}
	.eyebrow,
	.empty-kicker {
		margin: 0 0 6px;
		color: var(--desk-green);
		font: 700 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	h1 {
		margin: 0;
		font: 800 clamp(38px, 7vw, 62px) / 0.96 'Playfair Display', Georgia, serif;
		letter-spacing: -0.025em;
	}
	.new-recipe,
	.empty-action {
		display: inline-block;
		cursor: pointer;
		border: 1.5px solid var(--desk-green);
		border-radius: 3px;
		background: var(--desk-green);
		color: #f8f1e2;
		padding: 11px 14px;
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
	.deck {
		max-width: 46rem;
		margin: 14px 0 0;
		font-size: 17px;
		line-height: 1.5;
	}
	.desk-note {
		max-width: 46rem;
		margin: 8px 0 0;
		color: var(--desk-soft);
		font-size: 13px;
		font-style: italic;
	}
	.notice,
	.banner {
		margin: 18px 0 0;
		padding: 11px 14px;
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
	.box-grid {
		display: grid;
		grid-template-columns: minmax(15.5rem, 19rem) minmax(0, 1fr);
		gap: clamp(20px, 3.5vw, 40px);
		align-items: start;
		margin-top: 30px;
	}
	.drawer {
		position: sticky;
		top: 1.5rem;
		padding: 16px 14px 14px;
		border: 1px solid var(--desk-rule);
		border-radius: 4px;
		background: #f7efdfcc;
		box-shadow:
			0 1px 0 #fff inset,
			0 18px 30px -28px #2a1a12;
	}
	.drawer-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 10px;
		padding: 0 6px 10px;
		border-bottom: 1px solid var(--desk-ink);
	}
	.drawer-head h2 {
		margin: 0;
		font: 700 19px/1.1 'Playfair Display', Georgia, serif;
	}
	.drawer-head span {
		color: var(--desk-soft);
		font: 600 9.5px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.recipe-index {
		margin: 0;
		padding: 8px 0 0;
		list-style: none;
	}
	.recipe-index li {
		margin: 0 0 6px;
	}
	.recipe-tab {
		position: relative;
		display: flex;
		gap: 11px;
		padding: 11px 10px 11px 8px;
		border-left: 3px solid transparent;
		border-radius: 2px;
		color: inherit;
		text-decoration: none;
		transition:
			background-color 160ms ease-out,
			border-color 160ms ease-out,
			translate 160ms ease-out;
	}
	.recipe-tab:hover {
		background: #fffaf0cc;
		translate: 2px 0;
	}
	.recipe-tab.current {
		border-left-color: var(--desk-green);
		background: #fffaf0;
		box-shadow: 0 8px 16px -14px #2a1a12;
	}
	.punch {
		flex: none;
		width: 9px;
		height: 9px;
		margin-top: 4px;
		border: 1px solid #b9a789;
		border-radius: 50%;
		background: var(--desk-paper);
	}
	.tab-copy {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.tab-copy strong {
		font: 700 15px/1.2 'Playfair Display', Georgia, serif;
		overflow-wrap: anywhere;
	}
	.tab-host {
		margin-top: 2px;
		color: var(--desk-soft);
		font-size: 11.5px;
		line-height: 1.3;
		overflow-wrap: anywhere;
	}
	.tab-meta,
	.tab-fields {
		color: var(--desk-soft);
		font: 600 8.5px/1.4 'Inter', system-ui, sans-serif;
		letter-spacing: 0.08em;
		text-transform: uppercase;
	}
	.tab-fields {
		margin-top: 3px;
		color: var(--desk-green);
		letter-spacing: 0.04em;
		text-transform: none;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}
	.drawer-empty {
		padding: 19px 6px 14px;
	}
	.drawer-empty p {
		margin: 0 0 8px;
		color: var(--desk-soft);
		font-style: italic;
	}
	.drawer-empty a,
	.drawer-foot {
		color: var(--desk-soft);
		font-size: 12px;
	}
	.drawer-empty a {
		font-weight: 600;
		text-underline-offset: 3px;
	}
	.drawer-foot {
		margin: 12px 4px 0;
		padding-top: 10px;
		border-top: 1px solid var(--desk-rule);
		font-style: italic;
		line-height: 1.4;
	}
	.card-slot {
		min-width: 0;
	}
	.card-slot > .banner + .banner {
		margin-top: 8px;
	}
	.empty-card {
		position: relative;
		min-height: 28rem;
		border: 1px solid var(--desk-rule);
		border-radius: 3px;
		background: #fdf8ec;
		box-shadow:
			0 1px 0 #fff inset,
			0 24px 48px -38px #241a12;
	}
	.empty-tab {
		position: absolute;
		top: -13px;
		left: 30px;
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
		margin: 0 auto;
		padding: clamp(48px, 9vw, 90px) 28px 40px;
		text-align: center;
	}
	.empty-body h2 {
		margin: 0;
		font: 800 clamp(30px, 5vw, 44px) / 1.05 'Playfair Display', Georgia, serif;
	}
	.empty-body > p:not(.empty-kicker) {
		margin: 12px 0 22px;
		color: var(--desk-soft);
		font-size: 16px;
		line-height: 1.5;
	}
	.empty-action {
		display: inline-block;
	}
	.empty-steps {
		display: flex;
		justify-content: center;
		gap: 10px 26px;
		margin: 28px 0 0;
		padding: 0;
		list-style: none;
		color: var(--desk-soft);
		font: 600 10px/1.4 'Inter', system-ui, sans-serif;
		letter-spacing: 0.04em;
	}
	.empty-steps li {
		display: flex;
		align-items: baseline;
		gap: 6px;
	}
	.empty-steps span {
		color: var(--desk-green);
		font: 700 13px/1 'Playfair Display', Georgia, serif;
	}
	.empty-help {
		max-width: 30rem;
		margin: 24px auto 0;
		padding-top: 14px;
		border-top: 1px solid var(--desk-rule);
		text-align: left;
	}
	.empty-help summary {
		cursor: pointer;
		color: var(--desk-soft);
		font: 600 9.5px/1.2 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
	}
	.empty-help p {
		margin: 10px 0 0;
		color: var(--desk-soft);
		font-size: 13px;
		line-height: 1.5;
	}
	.empty-help code {
		padding: 1px 4px;
		border-radius: 2px;
		background: #eee2cc;
		font-size: 0.92em;
	}
	@media (max-width: 860px) {
		.box-grid {
			grid-template-columns: 1fr;
		}
		.drawer {
			position: static;
		}
		.recipe-index {
			display: grid;
			grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
			gap: 0 8px;
		}
	}
	@media (max-width: 640px) {
		.recipe-desk {
			padding-inline: 1rem;
		}
		.title-row {
			align-items: flex-start;
			flex-direction: column;
		}
		.deck {
			font-size: 15px;
		}
		.empty-steps {
			flex-direction: column;
			align-items: flex-start;
			width: fit-content;
			margin-inline: auto;
		}
		.box-grid {
			margin-top: 22px;
		}
	}
	@media (prefers-reduced-motion: no-preference) {
		.recipe-index li {
			animation: tab-in 260ms cubic-bezier(0.23, 1, 0.32, 1) both;
			animation-delay: calc(var(--i) * 28ms);
		}
		.card-slot > :global(.recipe-card),
		.empty-card {
			animation: card-in 220ms cubic-bezier(0.23, 1, 0.32, 1) both;
		}
	}
	@keyframes tab-in {
		from {
			opacity: 0;
			translate: -5px 0;
		}
	}
	@keyframes card-in {
		from {
			opacity: 0;
			translate: 0 7px;
			scale: 0.995;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.recipe-tab,
		.new-recipe,
		.empty-action {
			transition: none;
		}
	}
	.recipe-desk :global(:focus-visible) {
		outline: 2px solid var(--desk-red);
		outline-offset: 3px;
	}
</style>
