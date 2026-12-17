<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { markEditionViewed } from '#lib/paper/editionViews.js';
	import Reader from '#lib/reader/Reader.svelte';
	import ComposeFailureNote from '#lib/reader/ComposeFailureNote.svelte';
	import EditionHeadHints from '#lib/reader/EditionHeadHints.svelte';
	import type { PageProps } from './$types';
	let { data }: PageProps = $props();

	afterNavigate(() => markEditionViewed(data.slug, data.edition.number));
</script>

<ComposeFailureNote failure={data.composeFailure ?? null} /><EditionHeadHints {data} />
{#key `${data.slug}:${data.edition.number}`}
 <Reader {data} prefs={data.prefs ?? null} />
{/key}
