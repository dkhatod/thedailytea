<script lang="ts">
	import Media from './Media.svelte';
	import type { ItemProps } from './props';

	// A photograph with its caption; the title is the caption.
	let { item }: ItemProps = $props();
</script>

<figure>
	<Media image={item.image ?? { alt: 'Photo' }} ratio="aspect-[3/4]" />
	<figcaption class="mt-2">
		<p class="story-headline text-[14px] leading-snug text-(--ink-soft) italic">{item.title}</p>
		<p class="font-label mt-1 text-[10px] tracking-[0.16em] text-(--muted) uppercase">
			{item.source}
		</p>
	</figcaption>
</figure>
