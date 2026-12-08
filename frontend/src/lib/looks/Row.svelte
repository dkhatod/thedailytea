<script lang="ts">
	/**
	 * The `row` look: a square thumbnail, a title of two lines, a meta line, and
	 * a summary line at span 8 or wider (page-contract §5, design §5.4). A row
	 * without a picture keeps the thumbnail's box, so a list stays aligned.
	 */
	import type { EditionItem } from '../layout/types';
	import { facetsOf } from './facets';
	import { metaLine } from './draw';

	interface Props {
		item: EditionItem;
		span?: number;
	}

	let { item, span = 6 }: Props = $props();

	const facets = $derived(facetsOf(item));
	const meta = $derived(metaLine(facets));
	const wide = $derived(span >= 8);
</script>

<div class="look-row flex items-start gap-[8px]">
	<div class="h-[48px] w-[48px] shrink-0 overflow-hidden bg-(--rule-faint)">
		{#if facets.art}
			<img src={facets.art.url} alt="" class="h-full w-full object-cover" loading="lazy" />
		{/if}
	</div>
	<div class="min-w-0">
		<!-- svelte-ignore a11y_no_noninteractive_tabindex (a title is the keyboard handle for its item) -->
		<p class="font-body m-0 text-[13px] leading-[18px] font-semibold clamp-2" data-title="" tabindex="0">{facets.title}</p>
		{#if meta}
			<p class="font-body m-0 text-[13px] leading-[15px] text-(--muted) clamp-1">{meta}</p>
		{/if}
		{#if wide && facets.summary}
			<p class="font-body m-0 text-[13px] leading-[15px] text-(--ink-soft) clamp-1">
				{facets.summary}
			</p>
		{/if}
	</div>
</div>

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
