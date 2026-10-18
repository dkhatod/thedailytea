<script lang="ts">
	/**
	 * One frozen page, drawn where the composer put it (docs/reader-design.md §3,
	 * §10). Every number comes from the edition; this component measures nothing.
	 */
	import type { Edition } from '../layout/types';
	import { gridStyle, partBlocks, showsTitle, jumpLine, type DrawnPage } from '../layout/page';
	import { rendererFor } from '../renderers';
	import Blocks from '../renderers/Blocks.svelte';
	import Masthead from '../layout/Masthead.svelte';

	interface Props {
		page: DrawnPage;
		edition: Edition;
		/** The frozen page box, already resolved by the reader. */
		width: number;
		height: number;
		columns: number;
		gutter: number;
		rows: number;
		rowPx: number;
		/** Where this sheet sits in the reader's coordinate space. */
		x: number;
		y: number;
		/** True for a sheet outside the open group while the group is on screen. */
		dim?: boolean;
	}

	let { page, edition, width, height, columns, gutter, rows, rowPx, x, y, dim = false }: Props = $props();

	const stories = $derived(page.items.filter((placed) => showsTitle(placed.item)).length);
	const sources = $derived(
		new Set(page.items.map((placed) => placed.item.source).filter(Boolean)).size
	);
</script>

<article
	class="sheet absolute overflow-hidden bg-(--paper) text-(--ink)"
	class:is-dim={dim}
	style="left: {x}px; top: {y}px; width: {width}px; height: {height}px;"
	data-page={page.key}
	id="page-{page.key}"
>
	<!-- The composer's rows are the paper's rows, so the nameplate is a grid item
	     spanning the rows it reserved. No arithmetic, no duplicated constants. -->
	<div
		class="grid h-full w-full px-(--page-margin) py-(--page-margin)"
		style="grid-template-columns: repeat({columns}, minmax(0, 1fr)); grid-template-rows: repeat({rows}, {rowPx}px); column-gap: {gutter}px;"
	>
		{#if page.mastheadRows > 0}
			<div style="grid-row: 1 / span {page.mastheadRows}; grid-column: 1 / -1;">
				<Masthead
					paperName={edition.paperName}
					number={edition.number}
					localDate={edition.localDate}
					label={page.key}
					stories={stories}
					sources={sources}
				/>
			</div>
		{:else}
			<p
				class="font-label flex justify-between border-b border-(--rule-strong) pb-1 text-[10px] tracking-[0.22em] uppercase"
				style="grid-row: 1 / span 1; grid-column: 1 / -1;"
			>
				<span>{page.key}</span>
				<span>The Daily Tea · {edition.localDate}</span>
				<span>No. {edition.number}</span>
			</p>
		{/if}

		{#each page.items as { item, placement } (`${item.sectionKey}:${item.position}`)}
			{@const part = placement.part ?? 1}
			{@const jump = jumpLine(item)}
			<div
				class="overflow-hidden"
				style={gridStyle(placement)}
				data-item={`${item.sectionKey}:${item.position}`}
			>
				{#if part > 1 || placement.blockStart !== null}
					<!-- A placement that names its own text prints only that range
					     (ADR-0013 §11). Drawing the whole body would print the story twice. -->
					{#if showsTitle(item)}
						<h3 class="story-headline font-headline mt-1 text-[22px] leading-[1.12] font-bold">
							{item.title ?? 'Untitled'}
						</h3>
					{/if}
					<div class="story-body font-body text-[length:var(--reader-size)] leading-(--reader-leading)">
						<Blocks blocks={partBlocks(item)} />
					</div>
				{:else}
					{@const Renderer = rendererFor(item.type)}
					<Renderer
						{item}
						style={placement.role === 'pull_quote' ? 'compact' : 'list'}
						timezone={edition.timezone}
						localDate={edition.localDate}
						span={placement.colSpan}
					/>
				{/if}
				{#if jump}
					<button
						type="button"
						class="font-label mt-1 text-[10px] tracking-[0.16em] text-(--muted) uppercase underline decoration-dotted"
						data-goto={placement.continuesOnPage ?? placement.continuedFromPage}
					>
						{jump}
					</button>
				{/if}
			</div>
		{/each}
	</div>
</article>

<style>
	/* Spotlight: everything but the open group steps back, so the eye has one
	   page at a time (docs/reader-design.md §8). Plain CSS, not @apply, so the
	   server-render tests need no Tailwind compile. */
	.sheet {
		transition: filter 340ms ease;
	}
	.sheet.is-dim {
		filter: brightness(0.5) saturate(0.92);
	}
</style>
