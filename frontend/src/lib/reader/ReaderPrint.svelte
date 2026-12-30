<script lang="ts">
 import { setContext } from 'svelte';
 import { PRINTED_PASSAGE_CONTEXT } from './printedPassage';
 import { PAPER_TONE_CONTEXT } from './paperTone';
 setContext(PRINTED_PASSAGE_CONTEXT, undefined);
 setContext(PAPER_TONE_CONTEXT, undefined);
 import type { EditionPageData } from '../layout/types';
 import type { ReaderPagePlan } from '../curated/page-plan';
 import PrintEdition from './PrintEdition.svelte';
 let { data, printPlan }: { data: EditionPageData; printPlan: ReaderPagePlan | null } = $props();
</script>
<svelte:head>
 <title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>
<div class="print-edition" aria-hidden="true"><PrintEdition {data} {printPlan} /></div>
<style>
 .print-edition { display: none; }
 @media print { .print-edition { display: block; } }
</style>
