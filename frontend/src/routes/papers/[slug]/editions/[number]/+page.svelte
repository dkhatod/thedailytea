<script lang="ts">
	import Reader from '#lib/reader/Reader.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>

<Reader {data} prefs={data.prefs ?? null} />
