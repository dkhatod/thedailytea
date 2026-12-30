<script lang="ts">
	import HomePrint from '#lib/curated/HomePrint.svelte';
	import EditionStamp from '../../../../../../lib/layout/EditionStamp.svelte';
	import { stampHeaderOf } from '../../../../../../lib/layout/editionStamp';
	import PrintEdition from '#lib/reader/PrintEdition.svelte';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
	const home = $derived(data.homePrint === true);
	const stampHeader = $derived(stampHeaderOf(data.edition));
</script>

<svelte:head>
	<title
		>{data.edition.paperName} · No. {data.edition.number} · {home
			? 'Home zine'
			: 'A4 print'}</title
	>
</svelte:head>

{#snippet homeStamp()}
	<EditionStamp stamp={data.editionStamp ?? null} header={stampHeader} compact />
{/snippet}

<main class="print-output">
	<nav class="print-mode" aria-label="Print output">
		{#if home}
			<a href="?">A4 pages</a>
		{:else}
			<a href="?home=1">Home zine</a>
		{/if}
	</nav>
	{#if home}
		{#if data.printPlan}
			<p class="print-caption">
				Pages 1–{Math.min(data.printPlan.pages.length, 8)} of {data.printPlan.pages.length} on
				one A4 sheet. Fold and cut along the marks.
			</p>
			<div class="home-print-scroll">
				<HomePrint plan={data.printPlan} foot={homeStamp} />
			</div>
		{:else}
			<p class="print-unavailable">The A4 print edition is unavailable for this edition.</p>
			<EditionStamp stamp={data.editionStamp ?? null} header={stampHeader} compact />
		{/if}
	{:else}
		<PrintEdition {data} printPlan={data.printPlan} />
	{/if}
</main>

<style>
	.print-output {
		max-width: 100%;
		overflow-x: auto;
		padding: 24px 0;
		background: var(--desk);
		color: var(--desk-ink);
	}
	.print-mode,
	.print-caption,
	.print-unavailable {
		width: min(100% - 48px, 1123px);
		margin: 0 auto 12px;
		font-size: 14px;
	}
	.print-mode a {
		color: inherit;
		text-decoration: underline;
	}
	.home-print-scroll {
		overflow-x: auto;
		padding: 0 24px;
	}
	@media screen {
		.print-output :global(.curated-print-sheet) {
			margin: 0 auto 24px;
		}
		.print-output :global(.curated-print-sheet:last-child) {
			margin-bottom: 0;
		}
		.home-print-scroll :global(.home-print-sheet) {
			margin: 0 auto;
		}
	}
	@media print {
		.print-output {
			overflow: visible;
			padding: 0;
			background: #fff;
			color: #000;
		}
		.print-mode,
		.print-caption {
			display: none;
		}
		.home-print-scroll {
			overflow: visible;
			padding: 0;
		}
	}
</style>
