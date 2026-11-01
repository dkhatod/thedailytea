<script lang="ts">
	import { textColumnClass } from '../layout/columns';
	import Blocks from './Blocks.svelte';
	import Label from './Label.svelte';
	import Media from './Media.svelte';
	import { facetsOf } from '../looks/facets';
	import type { ItemProps } from './props';

	// A still and the write-up. Nothing plays and nothing links out.
	let { item, span = 1 }: ItemProps = $props();

	const facets = $derived(facetsOf(item));
	const still = $derived(
		facets.art
			? { url: facets.art.url, alt: item.image?.alt ?? facets.title }
			: {
					alt: item.durationMinutes ? `Video · ${item.durationMinutes} min` : 'Video'
				}
	);
	const blocks = $derived(
		item.body ?? (facets.summary ? [{ kind: 'paragraph' as const, text: facets.summary }] : [])
	);
</script>

<Media image={still} ratio="aspect-video" />
<div class="mt-3">
	<Label {item} />
	<!-- svelte-ignore a11y_no_noninteractive_tabindex (a headline is the keyboard handle for its article) -->
<h3 class="story-headline font-headline mt-1 text-[24px] leading-[1.12] font-bold" tabindex="0">
		{facets.title || 'Untitled'}
	</h3>
	{#if blocks.length > 0}
		<div
			class={['story-body mt-2 text-justify text-[15px] leading-[1.55] hyphens-auto [&>p]:mb-2.5 [&>p]:indent-4', textColumnClass(span), span > 1 && 'min-[900px]:gap-x-[18px] min-[900px]:[column-rule:1px_solid_rgb(31_26_20/0.3)]']}
		>
			<Blocks {blocks} />
		</div>
	{/if}
</div>
