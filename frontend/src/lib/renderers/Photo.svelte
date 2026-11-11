<script lang="ts">
	import Media from './Media.svelte';
	import { facetsOf } from '../looks/facets';
	import type { ItemProps } from './props';

	// A photograph with its caption; the title is the caption.
	let { item }: ItemProps = $props();
	const facets = $derived(facetsOf(item));
	const plate = $derived(
		facets.art ? { url: facets.art.url, alt: item.image?.alt ?? facets.title } : undefined
	);
</script>

<figure>
	<Media image={plate ?? { alt: 'Photo' }} ratio="aspect-[3/4]" />
	<figcaption class="mt-2">
		<p class="story-headline text-[14px] leading-snug text-(--ink-soft) italic">{facets.title}</p>
		<p class="font-label mt-1 text-[10px] tracking-[0.16em] text-(--muted) uppercase">
			{item.source}
		</p>
	</figcaption>
</figure>
