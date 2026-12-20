<script lang="ts">
	/**
	 * The `contents` look: one pointer, a headline and the page it names
	 * (ADR-0147, docs/composition-engine.md §3.5).
	 *
	 * The composer measured the headline only and stored the letter after the
	 * solve, so this component prints both and decides nothing: no page is
	 * recomputed here, and the line cannot grow past the rows that were charged.
	 */
	import type { EditionItem } from '../layout/types';
	import { facetsOf } from './facets';

	interface Props {
		item: EditionItem;
	}

	let { item }: Props = $props();

	const title = $derived(facetsOf(item).title);
	const page = $derived(item.display?.pointer ?? null);
</script>

<p class="look-contents font-body m-0 flex items-baseline gap-2 text-[13px] leading-[18px]">
	<!-- svelte-ignore a11y_no_noninteractive_tabindex (a title is the keyboard handle for its item) -->
	<span class="clamp-2" data-title="" tabindex="0">{title}</span>
	{#if page}
		<span class="leader" aria-hidden="true"></span>
		<span class="font-label tracking-[0.12em] whitespace-nowrap">{page}</span>
	{/if}
</p>

<style>
	/* Two lines, hard: the pointer's line maximum (page-contract §3.5). */
	.clamp-2 {
		display: -webkit-box;
		-webkit-box-orient: vertical;
		line-clamp: 2;
		-webkit-line-clamp: 2;
		overflow: hidden;
	}

	/* The dot leader a printed contents line carries, on no row of its own. */
	.leader {
		flex: 1 1 auto;
		border-bottom: 1px dotted var(--rule);
		transform: translateY(-0.2em);
		min-width: 0.75rem;
	}
</style>
