<script lang="ts">
	import type { EditionPageData } from '../layout/types';
	import CuratedPrint from '../curated/Print.svelte';
 import type { ReaderPagePlan } from '../curated/page-plan';

	interface Props {
		data: EditionPageData;
        printPlan?: ReaderPagePlan | null;
	}

	let { data, printPlan = null }: Props = $props();

	const plan = $derived(printPlan?.frame_id === 'a4' ? printPlan : (data.edition.pagePlan?.frame_id === 'a4' ? data.edition.pagePlan : null));
</script>

{#if plan}
	<CuratedPrint {plan} />
{:else}
 <p>The A4 print edition is unavailable. Please retry before printing.</p>
{/if}
