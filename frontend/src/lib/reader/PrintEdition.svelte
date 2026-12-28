<script lang="ts">
	import type { EditionPageData } from '../layout/types';
	import CuratedPrint from '../curated/Print.svelte';
	import EditionStamp from '../layout/EditionStamp.svelte';
	import { stampHeaderOf } from '../layout/editionStamp';
 import type { ReaderPagePlan } from '../curated/page-plan';

	interface Props {
		data: EditionPageData;
        printPlan?: ReaderPagePlan | null;
	}

	let { data, printPlan = null }: Props = $props();

	const plan = $derived(printPlan?.frame_id === 'a4' ? printPlan : (data.edition.pagePlan?.frame_id === 'a4' ? data.edition.pagePlan : null));
	const stampHeader = $derived(stampHeaderOf(data.edition));
</script>

{#snippet printFoot()}
	<EditionStamp stamp={data.editionStamp ?? null} header={stampHeader} compact />
{/snippet}

{#if plan}
	<CuratedPrint {plan} credits={data.edition.credits ?? []} foot={printFoot} />
{:else}
 <p>The A4 print edition is unavailable for this edition.</p>
 <EditionStamp stamp={data.editionStamp ?? null} header={stampHeader} compact />
{/if}
