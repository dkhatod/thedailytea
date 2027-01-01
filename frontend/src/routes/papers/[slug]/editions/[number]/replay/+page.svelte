<script lang="ts">
	import ReplayCompare from '../../../../../../lib/layout/ReplayCompare.svelte';
	import ReplayReceiptCard from '../../../../../../lib/layout/ReplayReceiptCard.svelte';
	import { compareReplayReceipts } from '../../../../../../lib/layout/replayLab';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
	const backHref = $derived(
		`/papers/${encodeURIComponent(data.slug)}/editions/${data.edition.number}`
	);
	const comparison = $derived(
		data.recipeChecked && data.recipeReceipt
			? compareReplayReceipts(data.renderReceipt, data.recipeReceipt)
			: null
	);
</script>

<svelte:head>
	<title>Replay lab · No. {data.edition.number}</title>
</svelte:head>

<main class="replay-lab">
	<nav class="lab-nav back-link print:hidden" aria-label="Edition">
		<a href={backHref}>Back to edition No. {data.edition.number}</a>
	</nav>

	<header class="lab-head">
		<p class="eyebrow">Edition check</p>
		<h1>Replay lab</h1>
		<p class="lab-edition">
			Paper {data.slug} · No. {data.edition.number} · {data.edition.localDate}
		</p>
		<p class="lab-lede">
			See what the stored pages verify, then ask to recompose the editorial edition from its
			frozen recipe. Nothing here writes or reads live sources.
		</p>
	</header>

	<section class="run-panel" aria-label="Recipe recomposition">
		<form method="get" class="run-form print:hidden">
			<input type="hidden" name="check" value="recipe" />
			<button type="submit" class="run-button">Run recomposition</button>
		</form>
		<p class="run-note">
			Runs the editorial recipe check on the server; it may take a moment and never changes the
			stored edition.
		</p>
	</section>

	{#if comparison && data.recipeReceipt}
		<ReplayCompare
			render={data.renderReceipt}
			recipe={data.recipeReceipt}
			{comparison}
		/>
	{:else}
		<div class="single-card">
			<ReplayReceiptCard receipt={data.renderReceipt} />
		</div>
	{/if}

	<section class="lab-limits" aria-labelledby="limits-heading">
		<h2 id="limits-heading">What this lab does and does not prove</h2>
		<ul>
			<li>
				The render check verifies stored plan, wire, manifest and shipped assets. It never runs the
				recipe.
			</li>
			<li>
				Recipe recomposition covers editorial editions and stored section editions from their
				frozen recipe; a recipe without recorded inputs answers unavailable.
			</li>
			<li>
				Picture bindings are reconstructed from the frozen recipe and verified against the edition's stored picture rows; the lab never refetches sources.
			</li>
			<li>No receipt is cached or stored in the page; each load checks again.</li>
		</ul>
	</section>
</main>

<style>
	.replay-lab {
		max-width: 960px;
		margin: 0 auto;
		padding: 2rem 1.25rem 3rem;
		color: var(--ink);
		font-family: var(--font-body, Georgia, serif);
		line-height: 1.55;
	}
	.lab-nav {
		margin-bottom: 1.25rem;
		font-size: 12px;
	}
	.lab-nav a {
		color: var(--ink-soft);
		text-decoration: underline;
	}
	.lab-nav a:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.eyebrow {
		margin: 0;
		color: var(--muted);
		font-size: 11px;
		letter-spacing: 0.22em;
		text-transform: uppercase;
	}
	h1 {
		margin: 0.25rem 0 0;
		font-size: clamp(1.75rem, 4vw, 2.5rem);
		line-height: 1.1;
	}
	.lab-edition {
		margin: 0.35rem 0 0;
		color: var(--ink-soft);
		font-size: 13px;
	}
	.lab-lede {
		max-width: 42rem;
		margin: 0.75rem 0 0;
		font-size: 15px;
	}
	.run-panel {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.6rem 1rem;
		margin-top: 1.25rem;
		padding: 0.75rem 0;
		border-top: 1px solid var(--rule-strong);
		border-bottom: 1px solid var(--rule);
	}
	.run-button {
		padding: 0.45rem 0.9rem;
		border: 1px solid var(--rule-strong);
		border-radius: 3px;
		background: var(--paper);
		color: var(--ink);
		font: inherit;
		font-size: 13px;
		cursor: pointer;
	}
	.run-button:hover {
		border-color: var(--accent);
	}
	.run-button:focus-visible {
		outline: 2px solid var(--accent);
		outline-offset: 2px;
	}
	.run-note {
		flex: 1 1 20rem;
		margin: 0;
		color: var(--muted);
		font-size: 12px;
	}
	.single-card {
		margin-top: 1rem;
	}
	.lab-limits {
		margin-top: 2rem;
		padding-top: 0.75rem;
		border-top: 1px solid var(--rule);
		font-size: 13px;
	}
	.lab-limits h2 {
		margin: 0 0 0.4rem;
		font-size: 11px;
		font-weight: 700;
		letter-spacing: 0.16em;
		text-transform: uppercase;
	}
	.lab-limits ul {
		margin: 0;
		padding-left: 1.1rem;
		color: var(--ink-soft);
	}
	.lab-limits li + li {
		margin-top: 0.25rem;
	}
	@media print {
		.replay-lab {
			max-width: none;
			padding: 0;
		}
		.back-link,
		.run-form,
		.run-note {
			display: none;
		}
		.run-panel {
			border: 0;
			margin: 0;
			padding: 0;
		}
	}
</style>
