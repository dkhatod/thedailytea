<script lang="ts">
	/**
	 * The `line` look: one listings line, `title · subtitle · badge`, wrapped to
	 * two lines and clipped there (docs/composition-engine.md §5, design §5.3). The
	 * composer charged two lines at most, so a third is never drawn.
	 */
	import type { EditionItem } from '../layout/types';
	import { facetsOf } from './facets';
	import { joinedLine } from './draw';

	interface Props {
		item: EditionItem;
	}

	let { item }: Props = $props();

	const text = $derived(joinedLine(facetsOf(item)));
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex (a listing line is the keyboard handle for its item) -->
<p class="look-line font-body m-0 text-[13px] leading-[18px] clamp-2" data-title="" tabindex="0">
	{text}
</p>

<style>
	/* Two lines, hard: the unit's line maximum (page-contract §5). */
	.clamp-2 {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		line-clamp: 2;
		-webkit-line-clamp: 2;
		overflow: hidden;
	}
</style>
