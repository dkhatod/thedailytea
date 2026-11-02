<script lang="ts">
	/**
	 * The paper, drawn at its real geometry (ADR-0043; TASK-DK0104).
	 *
	 * The drawn page is the preview's frozen placements, rendered by the reader's
	 * own sheet component, scaled to fit the column. Nothing here re-derives an
	 * arrangement: if the composer put it on a row, this draws it on that row
	 * (RULE-006). A block on the drawing is the handle — one target per block,
	 * in the sheet's own grid, labelled with the block's name.
	 */
	import { onMount } from 'svelte';
	import PlacedSheet from '../reader/PlacedSheet.svelte';
	import { pageBox, placedPages, type DrawnPage } from '../layout/page';
	import type { Edition } from '../layout/types';
	import { blockId, blockRects, rectStyle, type BlockRect } from './blocks';
	import type { PreviewStatus } from './preview';

	interface Props {
		/** The composed draft, or null before the first answer. */
		edition: Edition | null;
		status: PreviewStatus;
		/** Why the last compose failed, or why the drawing is old. */
		message?: string | null;
		/** The paper's name, for the empty state and the caption. */
		paperName: string;
		/** The block the outline has open, drawn as chosen. */
		activeId?: string | null;
		/** A block's own name, from the layout: "Lead story", "Brief". */
		labelOf?: (rect: BlockRect) => string;
		onselect?: (rect: BlockRect) => void;
	}

	let {
		edition,
		status,
		message = null,
		paperName,
		activeId = null,
		labelOf,
		onselect
	}: Props = $props();

	/** The margins of the drawn sheet, in the sheet's own pixels. */
	const MARGIN = 28;

	let host = $state<HTMLDivElement | null>(null);
	let width = $state(0);
	/** The page the reader is looking at; the first when the answer changes. */
	let shown = $state(0);

	const box = $derived(edition ? pageBox(edition) : null);
	const pagesList = $derived(edition ? placedPages(edition) : []);
	const page: DrawnPage | null = $derived(pagesList[Math.min(shown, pagesList.length - 1)] ?? null);

	const sheetWidth = $derived((box?.content_width_px ?? 674) + MARGIN * 2);
	const sheetHeight = $derived((box?.content_height_px ?? 987) + MARGIN * 2);
	/** The tallest the drawing may be: a page must not run past the column. */
	const MAX_HEIGHT = 620;
	/** How much to shrink the sheet so it fits the column it is drawn in. */
	const scale = $derived(
		width > 0 ? Math.min(1, width / sheetWidth, MAX_HEIGHT / sheetHeight) : 0.4
	);

	const boxes = $derived(page ? blockRects(page) : []);
	const drawnItems = $derived(pagesList.reduce((sum, one) => sum + one.items.length, 0));

	// A new answer may have fewer pages than the one on screen.
	$effect(() => {
		if (shown > pagesList.length - 1) shown = 0;
	});

	onMount(() => {
		if (!host) return;
		const observer = new ResizeObserver(([entry]) => {
			width = entry.contentRect.width;
		});
		observer.observe(host);
		return () => observer.disconnect();
	});

	const statusText = $derived.by(() => {
		if (status === 'composing') return 'Composing your draft…';
		if (status === 'waiting') return 'Waiting for the draft to settle…';
		return null;
	});
</script>

<section class="preview" aria-label="The paper, drawn" data-testid="drawn-preview" data-status={status}>
	<header class="preview-head">
		<h2 class="preview-title">{paperName}</h2>
		{#if pagesList.length > 1}
			<div class="pages" role="group" aria-label="Drawn page">
				{#each pagesList as one, at (one.key)}
					<button
						type="button"
						aria-pressed={at === shown}
						onclick={() => (shown = at)}
						aria-label="Show page {one.key}">{one.key}</button
					>
				{/each}
			</div>
		{/if}
	</header>

	<div class="sheet-host" bind:this={host} data-testid="drawn-sheet">
		{#if edition && page && box}
			<div class="scaler" style="width: {sheetWidth * scale}px; height: {sheetHeight * scale}px;">
				<div
					class="inner"
					style="width: {sheetWidth}px; height: {sheetHeight}px; --page-margin-x: {MARGIN}px; --page-margin-y: {MARGIN}px; transform: scale({scale});"
				>
					<PlacedSheet
						{page}
						{edition}
						width={sheetWidth}
						height={sheetHeight}
						columns={box.columns}
						gutter={box.gutter_px}
						rows={box.rows}
						rowPx={box.row_px}
						x={0}
						y={0}
						labelVisible={false}
					>
						{#snippet overlay()}
							{#each boxes as rect (blockId(rect) + rect.page)}
								{@const chosen = activeId === blockId(rect)}
								<button
									type="button"
									class="handle"
									class:is-active={chosen}
									style={rectStyle(rect)}
									aria-label={`${labelOf?.(rect) ?? 'Block'} in {page.sectionKey}: edit its look and width`}
									aria-pressed={chosen}
									onclick={() => onselect?.(rect)}
									data-testid="block-handle"
									data-block={blockId(rect)}
								></button>
							{/each}
						{/snippet}
					</PlacedSheet>
				</div>
			</div>
		{:else}
			<div class="empty" data-testid="drawn-empty">
				<p class="empty-mark" aria-hidden="true">☙</p>
				{#if status === 'failed'}
					<p>{message ?? 'The preview is unavailable right now.'}</p>
					<p class="small">Your draft is safe. Save it, and the next edition will use it.</p>
				{:else if status === 'idle' || status === 'composing' || status === 'waiting'}
					<p>Composing your draft…</p>
					<p class="small">The page appears here, at the size it will print.</p>
				{:else}
					<p>Nothing to draw yet.</p>
					<p class="small">Add a source, and the draft will have something to print.</p>
				{/if}
			</div>
		{/if}
	</div>

	<p class="caption" role="status" data-testid="preview-status">
		{#if statusText}
			{statusText}
		{:else if message}
			{message}
		{:else if edition && drawnItems}
			{#if edition.geometry}
				{edition.geometry.columns} columns · {edition.pageCount ?? pagesList.length}
				{edition.pageCount === 1 ? 'page' : 'pages'} · {drawnItems}
				{drawnItems === 1 ? 'item' : 'items'} placed. Select a block to shape it.
			{:else}
				{drawnItems} {drawnItems === 1 ? 'item' : 'items'} placed. Select a block to shape it.
			{/if}
		{:else}
			The drawing updates as you change the draft. Nothing is saved until you save.
		{/if}
	</p>
</section>

<style>
	.preview {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}
	.preview-head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 0.5rem;
		border-bottom: 1px solid var(--pp-edge-2);
		padding-bottom: 0.3rem;
	}
	.preview-title {
		margin: 0;
		font-family: var(--font-headline);
		font-size: 0.95rem;
		font-weight: 600;
	}
	.pages {
		display: flex;
		gap: 0.25rem;
	}
	.pages button {
		font-family: var(--font-ui);
		font-size: 0.66rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		border: 1px solid var(--pp-edge-2);
		background: none;
		color: var(--pp-ink-2);
		padding: 0.1rem 0.35rem;
		cursor: pointer;
	}
	.pages button[aria-pressed='true'] {
		border-color: var(--pp-coffee);
		color: var(--pp-coffee);
	}
	.sheet-host {
		position: relative;
		display: flex;
		justify-content: center;
	}
	.scaler {
		position: relative;
		overflow: hidden;
		box-shadow: 0 10px 30px rgb(47 39 28 / 0.12);
		background: var(--paper);
	}
	.inner {
		transform-origin: top left;
	}
	/* The drawing is a picture of the page, not a reading surface: no pointer
	   events except on the handles, so a stray tap cannot follow a link out of
	   an unsaved draft. */
	.inner :global(.placed-sheet) {
		pointer-events: none;
	}
	.handle {
		position: relative;
		z-index: 3;
		pointer-events: auto;
		background: transparent;
		border: 1px dashed transparent;
		padding: 0;
		cursor: pointer;
		border-radius: 1px;
		transition: background 120ms ease, border-color 120ms ease;
	}
	.handle:hover,
	.handle:focus-visible {
		border-color: var(--pp-coffee);
		background: color-mix(in srgb, var(--pp-coffee) 7%, transparent);
		outline: none;
	}
	.handle:focus-visible {
		outline: 2px solid var(--pp-coffee);
		outline-offset: -2px;
	}
	.handle.is-active {
		border-color: var(--pp-coffee);
		background: color-mix(in srgb, var(--pp-coffee) 11%, transparent);
	}
	.empty {
		border: 1px solid var(--pp-edge-2);
		background: var(--pp-paper-2, transparent);
		padding: 2.5rem 1rem;
		text-align: center;
		color: var(--pp-ink-2);
		min-height: 12rem;
		display: flex;
		flex-direction: column;
		justify-content: center;
		gap: 0.35rem;
	}
	.empty p {
		margin: 0;
	}
	.empty-mark {
		font-size: 1.6rem;
		color: var(--pp-ink-3);
	}
	.empty .small {
		font-size: 0.8rem;
		color: var(--pp-ink-3);
	}
	.caption {
		margin: 0;
		font-family: var(--font-ui);
		font-size: 0.72rem;
		line-height: 1.4;
		color: var(--pp-ink-2);
	}
	@media (prefers-reduced-motion: reduce) {
		.handle {
			transition: none;
		}
	}
</style>
