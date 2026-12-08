<script lang="ts">
	/**
	 * The `agenda` look: a clock stub beside a title and a meta line, under the
	 * day header the composer charged to the entry that opens a group
	 * (page-contract §5, design §5.6). The header label is frozen on the
	 * placement, so the reader needs no timezone to draw what was charged.
	 */
	import type { EditionItem } from '../layout/types';
	import { facetsOf } from './facets';
	import { clockOf, metaLine } from './draw';

	interface Props {
		item: EditionItem;
		/** The edition's timezone, for the clock stub on this paper. */
		timezone: string;
	}

	let { item, timezone }: Props = $props();

	const facets = $derived(facetsOf(item));
	const meta = $derived(metaLine(facets));
	const clock = $derived(clockOf(facets.when, timezone));
	// The day header row is part of this entry's own box (design §5.6).
	const day = $derived(item.display?.day ?? null);
</script>

<div class="look-agenda">
	{#if day}
		<p class="font-label m-0 mb-1 text-[16px] leading-[18px] font-bold tracking-[0.06em] uppercase">
			{day}
		</p>
	{/if}
	<div class="flex items-baseline gap-[8px]">
		<span
			class="font-label w-[44px] shrink-0 text-[13px] leading-[18px] text-(--muted) tabular-nums"
		>
			{clock ?? ''}
		</span>
		<div class="min-w-0">
			<!-- svelte-ignore a11y_no_noninteractive_tabindex (a title is the keyboard handle for its item) -->
			<p class="font-body m-0 text-[13px] leading-[18px] font-semibold clamp-2" data-title="" tabindex="0">{facets.title}</p>
			{#if meta}
				<p class="font-body m-0 text-[13px] leading-[15px] text-(--muted) clamp-1">{meta}</p>
			{/if}
		</div>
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
