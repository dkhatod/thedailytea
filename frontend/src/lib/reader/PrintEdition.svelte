<script lang="ts">
	/**
	 * The print output: the edition as paper, drawn by whichever engine composed it.
	 *
	 * Print is a separate output, not a style of the screen (page kit §6). A curated edition
	 * prints its plan, one page per A4 sheet in the print palette; a legacy edition prints
	 * its placements in reading order, exactly as before (ADR-0089 §7).
	 */
	import type { EditionPageData } from '../layout/types';
	import EditionPage from '../layout/EditionPage.svelte';
	import CuratedPrint from '../curated/Print.svelte';

	interface Props {
		data: EditionPageData;
	}

	let { data }: Props = $props();

	const plan = $derived(data.edition.pagePlan ?? null);
</script>

{#if plan}
	<CuratedPrint {plan} />
{:else}
	<EditionPage {...data} />
{/if}
