<script lang="ts">
	import EditionPage from '#lib/layout/EditionPage.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>

<EditionPage {...data} />
