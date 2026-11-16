<script module lang="ts">
	import type { PageRef } from './readerModel';

	/** The cover-open flight: the joined spread flying from the tapped thumbnail. */
	export interface CoverFlight {
		/** The spread this flight is opening, for the settle guard. */
		gi: number;
		/** The joined spread's rect in stage px, at the landing camera. */
		rect: { x: number; y: number; w: number; h: number };
		dx: number;
		dy: number;
		k: number;
		tapped: 'left' | 'right' | 'solo';
		/** The spread's pages, in book order. */
		spread: [PageRef, PageRef];
		flying: boolean;
	}
</script>

<script lang="ts">
	/**
	 * The cover-open flight, as one overlay (docs/reader-rebuild-design.md
	 * (Camera and movement)).
	 *
	 * The joined spread — the tapped page and its partner — starts at the tapped
	 * thumbnail's rect and flies to the fitted spread. The world is veiled for
	 * the length of the flight, so the cover-to-spread swap happens out of sight
	 * and the real sheets take over in the same frame the flight ends. The
	 * overlay is inert and aria-hidden: it is decoration, never a reading surface.
	 */
	import type { DrawnPage } from '../layout/page';
	import type { Edition, PageBox } from '../layout/types';
	import Sheet from './Sheet.svelte';
	import type { PagePlan } from '../curated/page-plan';

	interface Props {
		flight: CoverFlight;
		pages: DrawnPage[];
		edition: Edition;
		pageSize: { w: number; h: number };
		grid: PageBox;
		/** A phone shows one page per turn, so the spread has no spine or partner. */
		narrow: boolean;
		/** The page's section name, already resolved by the reader. */
		sectionOf: (page: DrawnPage) => string;
		onFollow: (page: string) => void;
		/** The edition's page plan, when the curated engine composed it (ADR-0089 §7). */
		plan?: PagePlan | null;
	}

	let { flight, pages, edition, pageSize, grid, narrow, sectionOf, onFollow, plan = null }: Props =
		$props();

	// The flight state is mutable, so a typeof narrowing on flight.spread[i]
	// would not hold inside a block body; resolve the pages first.
	const left = $derived(typeof flight.spread[0] === 'number' ? pages[flight.spread[0]] : undefined);
	const right = $derived(typeof flight.spread[1] === 'number' ? pages[flight.spread[1]] : undefined);
</script>

{#snippet face(page: DrawnPage, side: 'left' | 'right')}
	<div class="cover-zoom-face {side}">
		<Sheet
			{page}
			{plan}
			{edition}
			width={pageSize.w}
			height={pageSize.h}
			x={0}
			y={0}
			sectionTitle={sectionOf(page)}
			{onFollow}
		/>
	</div>
{/snippet}

<div class="cover-zoom" aria-hidden="true" inert>
	<div
		class="cover-zoom-spread"
		class:flying={flight.flying}
		class:is-single={narrow}
		style="left: {flight.rect.x}px; top: {flight.rect.y}px; width: {flight.rect.w}px;
			height: {flight.rect.h}px; transform-origin: 0 0;
			transform: {flight.flying
				? 'translate3d(0, 0, 0) scale(1)'
				: `translate3d(${flight.dx}px, ${flight.dy}px, 0) scale(${flight.k})`};"
	>
		{#if left}{@render face(left, 'left')}{/if}
		{#if right}{@render face(right, 'right')}{/if}
		<div class="cover-zoom-spine" aria-hidden="true"></div>
	</div>
</div>

<style>
	.cover-zoom {
		position: absolute;
		inset: 0;
		z-index: 6;
		pointer-events: none;
	}
	/* `will-change` belongs here and not on the desk: this one element is the
	   only thing moving for the length of the flight, and it is unmounted as
	   soon as the flight lands. */
	.cover-zoom-spread {
		position: absolute;
		background: var(--paper);
		box-shadow: 0 26px 60px rgb(0 0 0 / 0.55);
		will-change: transform;
	}
	.cover-zoom-spread.flying {
		transition: transform var(--motion-flight) var(--motion-ease);
	}
	.cover-zoom-face {
		position: absolute;
		top: 0;
		height: 100%;
		width: 50%;
		overflow: hidden;
	}
	.cover-zoom-face.left {
		left: 0;
	}
	.cover-zoom-face.right {
		right: 0;
	}
	.cover-zoom-spread.is-single .cover-zoom-face {
		width: 100%;
	}
	.cover-zoom-spread.is-single .cover-zoom-face.right {
		right: auto;
		left: 0;
	}
	/* The spine: the two faces read as one book, the way the reading desk joins them. */
	.cover-zoom-spine {
		position: absolute;
		top: 0;
		bottom: 0;
		left: calc(50% - 5px);
		width: 10px;
		background: linear-gradient(
			90deg,
			rgb(20 15 10 / 0.3),
			transparent 42%,
			rgb(255 250 240 / 0.34) 50%,
			transparent 58%,
			rgb(20 15 10 / 0.3)
		);
	}
	.cover-zoom-spread.is-single .cover-zoom-spine {
		display: none;
	}
</style>
