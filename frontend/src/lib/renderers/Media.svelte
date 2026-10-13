<script lang="ts">
	import { safeHref } from '../layout/format';
	import type { ItemImage } from '../layout/types';

	interface Props {
		image: ItemImage;
		/** Tailwind aspect class, e.g. `aspect-video`. */
		ratio: string;
	}

	let { image, ratio }: Props = $props();

	const src = $derived(safeHref(image.url ?? null));
</script>

{#if src}
	<!-- Period look: photographs are set in warm greyscale. -->
	<img
		{src}
		alt={image.alt}
		loading="lazy"
		class="w-full object-cover grayscale-[0.9] sepia-[0.25] contrast-[1.05] {ratio}"
	/>
{:else}
	<!-- No file yet: a labelled placeholder, so the layout is the same either way. -->
	<div
		role="img"
		aria-label={image.alt}
		class="flex w-full items-center justify-center bg-(--photo) {ratio}"
	>
		<span class="font-label text-[0.65rem] tracking-[0.08em] text-(--muted) uppercase"
			>{image.alt}</span
		>
	</div>
{/if}
