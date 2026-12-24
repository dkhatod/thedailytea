<script lang="ts">
	import PrintEdition from '#lib/reader/PrintEdition.svelte';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number} · A4 print</title>
</svelte:head>

<main class="print-output">
	<PrintEdition {data} printPlan={data.printPlan} />
</main>

<style>
	.print-output {
		max-width: 100%;
		overflow-x: auto;
		padding: 24px 0;
		background: var(--desk);
	}
	@media screen {
		.print-output :global(.curated-print-sheet) {
			margin: 0 auto 24px;
		}
		.print-output :global(.curated-print-sheet:last-child) {
			margin-bottom: 0;
		}
	}
	@media print {
		.print-output {
			overflow: visible;
			padding: 0;
			background: #fff;
		}
	}
</style>
