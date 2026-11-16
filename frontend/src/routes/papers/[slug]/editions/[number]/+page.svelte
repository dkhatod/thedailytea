<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { markEditionViewed } from '#lib/paper/editionViews.js';
	import ComposeFailureNote from '#lib/reader/ComposeFailureNote.svelte';
	import Reader from '#lib/reader/Reader.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	afterNavigate(() => markEditionViewed(data.slug, data.edition.number));
</script>

<svelte:head>
	<title>{data.edition.paperName} · No. {data.edition.number}</title>
</svelte:head>

<ComposeFailureNote failure={data.composeFailure ?? null} />
<Reader {data} prefs={data.prefs ?? null} />
