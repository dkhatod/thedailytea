<script lang="ts">
	import { safeHref } from '../layout/format';
	import type { ItemImage } from '../layout/types';

	interface Props {
		image: ItemImage;
		/** Tailwind aspect class, e.g. `aspect-video`. */
		ratio: string;
		/** A frozen CSS aspect-ratio, when the edition carries one. */
		aspectRatio?: string | null;
		/** A printed plate crops to its box; the article view contains. */
		fit?: 'contain' | 'cover';
		/** Fill a box the caller measured (a figure run's rows). */
		fill?: boolean;
		/** Draw at the picture's own size instead of the full column. */
		natural?: boolean;
	}

	let {
		image,
		ratio,
		aspectRatio = null,
		fit = 'contain',
		fill = false,
		natural = false
	}: Props = $props();

	const src = $derived(safeHref(image.url ?? null));
	// A URL that fails to load keeps the same box and shows the placeholder:
	// a broken picture must not collapse the measured row it sits in.
	let failed = $state(false);
</script>

{#if src && !failed}
	<!-- Full colour on screen. A contained picture keeps its own edges, so it
	     carries no border: a box around it would outline empty space. -->
	<img
		{src}
		alt={image.alt ?? ''} data-alt-absent={image.alt ? undefined : ''}
		loading="lazy"
		class="w-full max-w-full {ratio}"
		class:h-full={fill}
		class:w-auto={natural}
		class:mx-auto={natural}
		class:object-contain={fit === 'contain'}
		class:object-cover={fit === 'cover'}
		style:aspect-ratio={aspectRatio ?? undefined}
		onerror={() => (failed = true)}
	/>
{:else}
	<!-- No file yet: a hatched, labelled placeholder, as in the mockup. -->
	<div
		role="img"
		aria-label={image.alt}
		class="flex w-full max-w-full items-end border border-(--rule-strong) bg-[repeating-linear-gradient(45deg,#d9d0bd,#d9d0bd_8px,#cfc5af_8px,#cfc5af_16px)] {ratio}"
		class:h-full={fill}
		class:w-auto={natural}
		class:mx-auto={natural}
		style:aspect-ratio={aspectRatio ?? undefined}
	>
		<span
			class="font-label w-full bg-(--paper) px-1.5 py-0.5 text-[10px] tracking-[0.12em] text-(--muted) uppercase"
			>{image.alt || 'Picture unavailable'}</span
		>
	</div>
{/if}
