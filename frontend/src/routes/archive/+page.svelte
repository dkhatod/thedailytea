<script lang="ts">
	import ArchiveView from './ArchiveView.svelte';
	import type { ArchivePageData } from './+page.server';
	let { data }: { data: ArchivePageData } = $props();
</script>

{#key data}<ArchiveView {data} />{/key}
