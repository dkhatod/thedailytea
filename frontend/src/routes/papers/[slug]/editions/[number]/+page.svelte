<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { markEditionViewed } from '#lib/paper/editionViews.js';
	import Reader from '#lib/reader/Reader.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	afterNavigate(() => {
		markEditionViewed(data.slug, data.edition.number);
	});
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>

<Reader {data} prefs={data.prefs ?? null} />
