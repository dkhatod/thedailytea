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
		class="w-full border border-(--rule-strong) object-cover grayscale-[0.9] sepia-[0.25] contrast-[1.05] {ratio}"
	/>
{:else}
	<!-- No file yet: a hatched, labelled placeholder, as in the mockup. -->
	<div
		role="img"
		aria-label={image.alt}
		class="flex w-full items-end border border-(--rule-strong) bg-[repeating-linear-gradient(45deg,#d9d0bd,#d9d0bd_8px,#cfc5af_8px,#cfc5af_16px)] {ratio}"
	>
		<span
			class="font-label w-full bg-(--paper) px-1.5 py-0.5 text-[8px] tracking-[0.12em] text-(--muted) uppercase"
			>{image.alt}</span
		>
	</div>
{/if}
