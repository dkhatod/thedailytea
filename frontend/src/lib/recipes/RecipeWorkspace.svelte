<script lang="ts">
	/**
	 * The workspace: one recipe on the left, the page's answer on the right.
	 *
	 * The desk owns the draft recipe and the page it points at, so a keystroke and
	 * a suggestion land in the same place. This component is keyed by recipe, so
	 * changing which recipe is open builds a new desk rather than reusing one.
	 */
	import { onMount } from 'svelte';
	import type { Recipe, RecipeDraft, RecipeIssue, RecipePreview } from './recipe';
	import { configFromDraft, configOf } from './recipe';
	import { RecipeDesk, deskConfig } from './live.svelte';
	import RecipeEditor from './RecipeEditor.svelte';
	import RecipeClippings from './RecipeClippings.svelte';
	import RecipePageMap from './RecipePageMap.svelte';

	let {
		recipe = null,
		draft = null,
		issues = [],
		notice = null,
		isNew = false,
		preview = null,
		previewError = null
	}: {
		recipe?: Recipe | null;
		draft?: RecipeDraft | null;
		issues?: RecipeIssue[];
		notice?: string | null;
		isNew?: boolean;
		preview?: RecipePreview | null;
		previewError?: string | null;
	} = $props();

	// The workspace is keyed by recipe, so the first values are the right ones.
	// svelte-ignore state_referenced_locally
	const desk = new RecipeDesk(deskConfig(draft ? configFromDraft(draft) : configOf(recipe)));

	// The no-JS preview form still answers; the live desk is simply preferred.
	const shown = $derived(desk.token !== null ? desk.items : (preview?.items ?? []));
	const total = $derived(desk.token !== null ? desk.pageItemCount : (preview?.item_count ?? 0));
	const trouble = $derived(desk.error ?? previewError);
	const asked = $derived(desk.token !== null || preview !== null);

	onMount(() => {
		// A saved recipe opens with its page already read: the reader lands on the
		// proof, not on a button.
		if (recipe && !draft && desk.config.url) void desk.read();
	});
</script>

<div class="workspace">
	<div class="form-pane">
		<RecipeEditor {recipe} {draft} {issues} {notice} {isNew} {desk} />
	</div>

	<aside class="proof-pane" aria-label="What the recipe reads">
		<RecipeClippings
			items={shown}
			{total}
			fields={desk.config.fields}
			status={desk.fieldStatus}
			error={trouble}
			busy={desk.asking || desk.reading}
			stale={desk.stale}
			turn={desk.turn}
			{asked}
		/>
		<RecipePageMap
			candidates={desk.candidates}
			picks={desk.picks}
			items={desk.config.items}
			fields={desk.config.fields}
			reading={desk.reading}
			read={desk.token !== null}
			onitems={(candidate) => desk.pickItems(candidate)}
			onfield={(key, pick) => desk.pickField(key, pick)}
		/>
	</aside>
</div>

<style>
	.workspace {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(19rem, 24rem);
		gap: clamp(20px, 3vw, 38px);
		align-items: start;
	}
	.proof-pane {
		position: sticky;
		top: 1.25rem;
		display: flex;
		flex-direction: column;
		gap: 22px;
		padding: 16px 18px 20px;
		border: 1px solid #d3c2a4;
		border-radius: 3px;
		background:
			linear-gradient(180deg, #fffdf7 0%, #f8f1e2 62%, #f4ebd9 100%);
		box-shadow:
			0 1px 0 #fff inset,
			0 18px 34px -30px #2a1a10;
	}
	@media (max-width: 1080px) {
		.workspace {
			grid-template-columns: 1fr;
		}
		/* One column reads in source order: the address, then the form, then what
		   came back. A phone has no room to answer beside the question. */
		.proof-pane {
			position: static;
		}
	}
</style>
