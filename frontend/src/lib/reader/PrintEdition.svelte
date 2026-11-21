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
 import type { PagePlan } from '../curated/page-plan';

	interface Props {
		data: EditionPageData;
        printPlan?: PagePlan | null;
	}

	let { data, printPlan = null }: Props = $props();

	const plan = $derived(printPlan?.frame_id === 'a4' ? printPlan : (data.edition.pagePlan?.frame_id === 'a4' ? data.edition.pagePlan : null));
</script>

{#if plan}
	<CuratedPrint {plan} />
{:else if data.edition.pagePlan || data.edition.planUrl || data.edition.composerVersion?.startsWith('curated/')}
 <p>The A4 print edition is unavailable. Please retry before printing.</p>
{:else}
	<EditionPage {...data} />
{/if}
