<script lang="ts">
	/**
	 * One sheet of the edition, drawn by whichever engine composed it (ADR-0089 §7).
	 *
	 * The reader mounts a sheet in five places and the camera only ever asks a page for a
	 * key, a count and a size, so the two engines meet here rather than inside
	 * `PlacedSheet` (885 lines, and the legacy page renderer). A curated edition draws the
	 * page plan's own page; a legacy edition draws the placed sheet exactly as before.
	 *
	 * The legacy props are declared rather than forwarded: a sheet's interface is what the
	 * reader mounts, and a named prop is the one a curator can search for.
	 */
	import type { Edition } from '../layout/types';
	import type { DrawnPage } from '../layout/page';
	import CuratedPage from '../curated/Page.svelte';
	import { frameOf } from '../curated/page-plan';
	import { planPageOf } from '../curated/reader';
	import PlacedSheet from './PlacedSheet.svelte';
	interface Props {
		/** The page as the camera names it; for a curated edition, `P<n>`. */
		page: DrawnPage;
		edition: Edition;
		width: number;
		height: number;
		x?: number;
		y?: number;
		off?: boolean;
		ready?: boolean;
		sectionTitle?: string;
		labelVisible?: boolean;
		labelScale?: number;
		onFollow?: (page: string) => void;
		highlight?: boolean;
		galleryCurrent?: boolean;
		interactive?: boolean;
	}

	let {
		page,
		edition,
		width,
		height,
		x = 0,
		y = 0,
		off = false,
		ready = false,
		sectionTitle,
		labelVisible = false,
		labelScale = 1,
		onFollow,
		highlight = false,
		galleryCurrent = false,
		interactive = false
	}: Props = $props();

	// A curated edition carries its plan; a legacy one has none, and draws its placements.
	const plan = $derived(edition.pagePlan ?? null);
	const planned = $derived(plan ? planPageOf(plan, page.key) : null);
</script>

{#if plan && planned}
	<!-- The camera names a sheet by `data-page`; a curated page's own `data-page` is its
	     number in the plan, so the sheet states the camera key itself. -->
	<div
		class="curated-sheet"
		class:is-ready={ready}
		data-sheet={page.key}
		style:width="{width}px"
		style:height="{height}px"
	>
		<CuratedPage page={planned} {plan} frame={frameOf(plan)} first={planned.n === 1} {interactive} interactiveItems={interactive ? edition.items.flatMap((item) => item.itemId ? [item.itemId] : []) : []} />
	</div>
{:else}
	<PlacedSheet
		{page}
		{edition}
		{width}
		{height}
		{x}
		{y}
		{off}
		{ready}
		{sectionTitle}
		{labelVisible}
		{labelScale}
		{onFollow}
		{highlight}
		{galleryCurrent}
	/>
{/if}

<style>
	/* The plan states every position inside the frame, so the sheet scales the page as
	   one unit: the sheet's box is the page's box, and nothing reflows inside it. */
	.curated-sheet {
		position: relative;
		flex: none;
		overflow: hidden;
		transform-origin: top left;
	}
</style>
