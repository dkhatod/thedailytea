<script lang="ts">
	import type { EditionPageData } from '../layout/types';
	import { editionHeadHints } from './readPathHints';

	let { data }: { data: EditionPageData } = $props();
	const hints = $derived(
		editionHeadHints({
			slug: data.slug,
			planUrl: data.edition.planUrl ?? null,
			frames: data.edition.frames ?? null,
			previous: data.previous?.number ?? null
		})
	);
</script>

<svelte:head>
	{#each hints.preloads as hint (hint.href)}
		<link
			rel={hint.rel}
			href={hint.href}
			as={hint.as}
			type={hint.type}
			crossorigin={hint.crossorigin}
			media={hint.media}
		/>
	{/each}
	{#if hints.speculation}
		{@html `<script type="speculationrules">${hints.speculation}</script>`}
	{/if}
</svelte:head>
