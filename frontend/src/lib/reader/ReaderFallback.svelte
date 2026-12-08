<script lang="ts">
 import EditionPage from '../layout/EditionPage.svelte';
 import type { EditionPageData } from '../layout/types';
 let { data }: { data: EditionPageData } = $props();
</script>
<!-- The reading-order edition remains available without JavaScript. -->
<div class="edition-fallback"><EditionPage {...data} /></div>
<style>@media print { .edition-fallback { display: none; } }</style>
