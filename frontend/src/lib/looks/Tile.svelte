<script lang="ts">
	/**
	 * The `tile` look: the picture in the block's one aspect, cropped to its box,
	 * then a two-line caption and a subtitle (page-contract §5, design §5.5). An
	 * item with no art keeps the box, so the grid stays whole.
	 */
	import type { EditionItem } from '../layout/types';
	import { facetsOf } from './facets';
	import { durationOf } from './draw';

	interface Props {
		item: EditionItem;
		/** The block's one aspect, `[width, height]`; 1:1 when it has no art. */
		aspect?: [number, number];
	}

	let { item, aspect = [1, 1] }: Props = $props();

	const facets = $derived(facetsOf(item));
	const duration = $derived(durationOf(facets));
</script>

<figure class="look-tile m-0">
	<div
		class="relative w-full overflow-hidden bg-(--rule-faint)"
		style="aspect-ratio: {aspect[0]} / {aspect[1]};"
	>
		{#if facets.art}
			<img src={facets.art.url} alt="" class="h-full w-full object-cover" loading="lazy" />
		{/if}
		{#if duration}
			<span
				class="font-label absolute right-1 bottom-1 bg-(--ink) px-1 tracking-[0.08em] text-(--paper)"
				style="font-size: 10px;"
			>
				{duration}
			</span>
		{/if}
	</div>
	{#if facets.title}
		<figcaption class="mt-[4px]">
			<!-- svelte-ignore a11y_no_noninteractive_tabindex (a title is the keyboard handle for its item) -->
			<p class="font-body m-0 text-[10px] leading-[14px] font-bold clamp-2" data-title="" tabindex="0">{facets.title}</p>
			{#if facets.subtitle}
				<p class="font-body m-0 text-[10px] leading-[13px] text-(--muted) clamp-1">
					{facets.subtitle}
				</p>
			{/if}
		</figcaption>
	{/if}
</figure>

<style>
	.clamp-2 {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		line-clamp: 2;
		-webkit-line-clamp: 2;
		overflow: hidden;
	}
	.clamp-1 {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		line-clamp: 1;
		-webkit-line-clamp: 1;
		overflow: hidden;
	}
</style>
