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
	import { onMount, type Snippet } from 'svelte';
	import PlacedSheet from '../reader/PlacedSheet.svelte';
	import { pageBox, placedPages, type DrawnPage } from '../layout/page';
	import type { Edition } from '../layout/types';
	import { blockId, blockRects, rectStyle, type BlockRect } from './blocks';
	import { spareSheets } from './spare';
	import type { PreviewStatus, SectionFill } from './preview';

	interface Props {
		/** The composed draft, or null before the first answer. */
		edition: Edition | null;
		status: PreviewStatus;
		/** Why the last compose failed, or why the drawing is old. */
		message?: string | null;
		/** The paper's name, for the empty state and the caption. */
		paperName: string;
		/** What each section may spend and spent, for the spare sheets. */
		fill?: readonly SectionFill[];
		/** True in Fullest: the view that may show an allowance unspent. */
		fullest?: boolean;
		/**
		 * The page to frame: the first page of the section the reader asked to see
		 * full. Without it the fullest proof opens on the front page, which is the
		 * one page that already printed.
		 */
		focusPage?: string | null;
		/**
		 * Offered only when the draft drew nothing: a paper with no shape to judge
		 * is the one paper sample type serves. The caller passes it for an empty
		 * drawing alone, so invented type never sits beside a real story.
		 */
		onSketch?: (() => void) | null;
		/**
		 * Why the draft drew nothing, in the reader's terms. A paper with sources
		 * that are quiet is not a paper with no sources, and telling it to add one
		 * sends the reader to fix the wrong thing.
		 */
		emptyHint?: string | null;
		/** The block the outline has open, drawn as chosen. */
		activeId?: string | null;
		/** A block's own name, from the layout: "Lead story", "Brief". */
		labelOf?: (rect: BlockRect) => string;
		onselect?: (rect: BlockRect) => void;
		controls?: Snippet;
	}

	let {
		edition,
		status,
		message = null,
		paperName,
		fill = [],
		fullest = false,
		focusPage = null,
		onSketch = null,
		emptyHint = null,
		activeId = null,
		labelOf,
		onselect,
		controls
	}: Props = $props();

	/** The margins of the drawn sheet, in the sheet's own pixels. */
	const MARGIN = 28;

	let host = $state<HTMLDivElement | null>(null);
	let width = $state(0);
	let viewportHeight = $state(0);
	let zoom = $state<number | null>(null);
	let pan: { id: number; x: number; y: number; left: number; top: number; moved: boolean } | null = null;
	let suppressClick = false;
	function startPan(event: PointerEvent) {
		if (!host || event.pointerType !== 'mouse' || event.button !== 0 || (host.scrollWidth <= host.clientWidth && host.scrollHeight <= host.clientHeight)) return;
		pan = { id: event.pointerId, x: event.clientX, y: event.clientY, left: host.scrollLeft, top: host.scrollTop, moved: false };
	}
	function movePan(event: PointerEvent) {
		if (!host || !pan || pan.id !== event.pointerId) return;
		const dx = event.clientX - pan.x;
		const dy = event.clientY - pan.y;
		if (!pan.moved && Math.hypot(dx, dy) < 5) return;
		if (!pan.moved) { pan.moved = true; host.setPointerCapture(event.pointerId); }
		host.scrollLeft = pan.left - dx;
		host.scrollTop = pan.top - dy;
		event.preventDefault();
	}
	function endPan() {
		if (pan?.moved) {
			suppressClick = true;
			setTimeout(() => { suppressClick = false; }, 0);
		}
		pan = null;
	}
	function setZoom(value: number | null) {
		zoom = value === null ? null : Math.max(0.2, Math.min(2, Math.round(value * 100) / 100));
		try { localStorage.setItem('paper-desk-proof-zoom', zoom === null ? 'fit' : String(zoom)); } catch { /* View preferences are optional. */ }
	}
	/** The page the reader is looking at; the first when the answer changes. */
	let shown = $state(0);

	const box = $derived(edition ? pageBox(edition) : null);
	const pagesList = $derived(edition ? placedPages(edition) : []);
	const page: DrawnPage | null = $derived(pagesList[Math.min(shown, pagesList.length - 1)] ?? null);

	const sheetWidth = $derived((box?.content_width_px ?? 674) + MARGIN * 2);
	const sheetHeight = $derived((box?.content_height_px ?? 987) + MARGIN * 2);
	/** The tallest the drawing may be. The width of the column is usually the
	    limiting constraint; the cap only stops a one-column layout from growing
	    the sheet past the comfortable print size on a tall screen. */
	const MAX_HEIGHT = 1100;
	/** How much to shrink the sheet so it fits the column it is drawn in. */
	const fitScale = $derived(
		width > 0 ? Math.min(1, width / sheetWidth, MAX_HEIGHT / sheetHeight, Math.max(220, viewportHeight - 180) / sheetHeight) : 0.4
	);
	const scale = $derived(zoom ?? fitScale);

	const boxes = $derived(page ? blockRects(page) : []);
	const drawnItems = $derived(pagesList.reduce((sum, one) => sum + one.items.length, 0));
	/**
	 * The allowance a section was given and did not fill. Fullest draws it, so a
	 * shape that needs stories the reader has not found yet is still visible
	 * (ADR-0047). Nothing prints on these sheets and each one says so.
	 */
	const spares = $derived(spareSheets(fill, fullest));

	// A new answer may have fewer pages than the one on screen.
	$effect(() => {
		if (shown > pagesList.length - 1) shown = 0;
	});
	// Frame the page the caller named, and go back to the front when the caller
	// asks for the whole paper. It acts on a change of `focusPage`, not on every
	// answer: a compose in paper scope must not snap the reader off the page they
	// were reading.
	let lastFocus: string | null = null;
	$effect(() => {
		const key = focusPage;
		if (key === lastFocus) return;
		lastFocus = key;
		if (key === null) {
			shown = 0;
			return;
		}
		const at = pagesList.findIndex((one) => one.key === key);
		if (at >= 0 && at !== shown) shown = at;
	});

	onMount(() => {
		try {
			const stored = localStorage.getItem('paper-desk-proof-zoom');
			const value = Number(stored);
			if (stored && stored !== 'fit' && value >= 0.2 && value <= 2) zoom = value;
		} catch { /* Use Fit when storage is unavailable. */ }
		const measureHeight = () => { viewportHeight = window.innerHeight; };
		measureHeight();
		window.addEventListener('resize', measureHeight);
		if (!host) return () => window.removeEventListener('resize', measureHeight);
		const observer = new ResizeObserver(([entry]) => {
			width = entry.contentRect.width;
		});
		observer.observe(host);
		return () => { observer.disconnect(); window.removeEventListener('resize', measureHeight); };
	});

	const statusText = $derived.by(() => {
		if (status === 'composing') return 'Composing your draft…';
		if (status === 'waiting') return 'Waiting for the draft to settle…';
		return null;
	});
</script>

<section
		class="preview"
		aria-label="The paper, drawn — {paperName}"
		data-testid="drawn-preview"
		data-status={status}
	>
	<header class="preview-head">
		<div class="zoom" role="group" aria-label="Proof zoom">
			<button type="button" aria-label="Zoom out" onclick={() => setZoom(scale - 0.1)}>−</button>
			<span data-testid="proof-zoom-value">{zoom === null ? 'Fit · ' : ''}{Math.round(scale * 100)}%</span>
			<button type="button" aria-label="Zoom in" onclick={() => setZoom(scale + 0.1)}>+</button>
			<button type="button" aria-label="Fit page" aria-pressed={zoom === null} onclick={() => setZoom(null)}>Fit</button>
		</div>
		{@render controls?.()}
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

	<!-- A compose in flight dims the old page instead of blanking it: the reader
	     keeps their bearings while the new drawing arrives. -->
	<!-- svelte-ignore a11y_no_noninteractive_tabindex: the scrollable proof must be keyboard accessible. -->
	<div
		class="sheet-host"
		role="region"
		aria-label="Paper proof"
		tabindex="0"
		bind:this={host}
		data-testid="drawn-sheet"
		data-stale={status === 'composing' || status === 'waiting'}
		data-pannable={zoom !== null && zoom > fitScale}
		onpointerdown={startPan}
		onpointermove={movePan}
		onpointerup={endPan}
		onpointercancel={endPan}
		onclickcapture={(event) => { if (suppressClick) { event.preventDefault(); event.stopPropagation(); suppressClick = false; } }}
	>
		<!-- An edition with nothing on it is not a page: a blank sheet reads as a
		     pane that failed to load. Say what is missing instead. -->
		{#if edition && page && box && drawnItems > 0}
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
									aria-label={`${labelOf?.(rect) ?? 'Block'}: edit its look and width`}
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
					<p class="small">Your draft is safe. Review your settings before trying again.</p>
				{:else if status === 'idle' || status === 'composing' || status === 'waiting'}
					<p>Composing your draft…</p>
					<p class="small">The page appears here, at the size it will print.</p>
				{:else}
					<p>Nothing to draw yet.</p>
					<p class="small"
						>{emptyHint ?? 'Add a source, and the draft will have something to print.'}</p
					>
					{#if onSketch}
						<!-- The sketch stops at the paper's ceiling instead of being
						     refused, so this action always answers with a drawing. -->
						<button type="button" class="empty-sketch" onclick={onSketch} data-testid="sketch-empty">
							See the shape with sample type
						</button>
						<p class="small">Sample type fills each allowance at its printed size. Nothing prints.</p>
					{/if}
				{/if}
			</div>
		{/if}
	</div>

	{#if spares.length}
		<!-- The unspent allowance, drawn as paper. A reader designing a paper has
		     to see the shape a full section would take, even when the sources hold
		     fewer stories than the shape needs (ADR-0047). -->
		<div class="spares" data-testid="spare-sheets">
			<p class="spares-head">
				{spares.length} spare {spares.length === 1 ? 'sheet' : 'sheets'} — allowance the
				sections have not spent. Nothing prints on
				{spares.length === 1 ? 'it' : 'them'}.
			</p>
			<div class="spares-row">
				{#each spares as spare (`${spare.sectionKey}:${spare.at}`)}
					<figure
						class="spare"
						style="aspect-ratio: {(box?.content_width_px ?? 674) + MARGIN * 2} / {(box?.content_height_px ?? 987) + MARGIN * 2};"
						title="{spare.title} · page {spare.at} of {spare.of}"
					>
						<span class="spare-title font-label">{spare.title}</span>
						<span class="spare-count">{spare.at} of {spare.of}</span>
					</figure>
				{/each}
			</div>
		</div>
	{/if}

	<p class="caption" class:visually-hidden={!statusText && !message} role="status" data-testid="preview-status">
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
		{/if}
	</p>
</section>

<style>
	.visually-hidden {
		position: absolute;
		width: 1px;
		height: 1px;
		padding: 0;
		margin: -1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
	.preview {
		display: flex;
		flex-direction: column;
		gap: 0.5rem;
	}
	.zoom { display: flex; align-items: center; gap: .25rem; margin-right: auto; font: .7rem var(--font-ui); color: var(--pp-ink-2); }
	.zoom button { min-width: 1.8rem; min-height: 1.8rem; border: 0; background: transparent; color: inherit; cursor: pointer; }
	.zoom button:hover, .zoom button[aria-pressed='true'] { background: var(--pp-wash); }
	.zoom button:focus-visible { outline: 2px solid var(--pp-mark); outline-offset: 1px; }
	.zoom span { min-width: 3rem; text-align: center; font-variant-numeric: tabular-nums; }
	.preview-head {
		display: flex;
		align-items: center;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 0.5rem;
		padding-bottom: 0.3rem;
		margin-bottom: 0.25rem;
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
		border-color: var(--pp-mark);
		color: var(--pp-mark);
	}
	.sheet-host {
		position: relative;
		overflow: auto;
		max-height: max(220px, calc(100vh - 180px));
	}
	.sheet-host[data-pannable='true'] { cursor: grab; }
	.sheet-host[data-pannable='true']:active { cursor: grabbing; }
	.sheet-host:focus-visible { outline: 2px solid var(--pp-mark); outline-offset: 2px; }
	/* The drawn page is a sheet on the desk: one hairline, a warm inner light at
	   the top edge, and a soft shadow under it (study `.sheet`). */
	.scaler {
		position: relative;
		margin-inline: auto;
		overflow: hidden;
		background: var(--paper);
		border: 1px solid var(--pp-edge-2);
		box-shadow:
			0 1px 0 rgb(255 255 255 / 0.85) inset,
			0 18px 26px -20px rgb(63 36 23 / 0.55);
		transition: opacity 200ms ease;
		animation: sheet-in 260ms cubic-bezier(0.2, 0.7, 0.2, 1);
	}
	.sheet-host[data-stale='true'] .scaler {
		opacity: 0.45;
	}
	@keyframes sheet-in {
		from {
			opacity: 0;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.scaler {
			animation: none;
			transition: none;
		}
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
		border-color: var(--pp-mark);
		background: var(--pp-wash);
		outline: none;
	}
	.handle:focus-visible {
		outline: 2px solid var(--pp-mark);
		outline-offset: -2px;
	}
	.handle.is-active {
		border-color: var(--pp-mark);
		background: color-mix(in srgb, var(--pp-mark) 11%, transparent);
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
	.spares {
		display: flex;
		flex-direction: column;
		gap: 0.35rem;
		margin-top: 0.2rem;
	}

	.spares-head {
		margin: 0;
		font-size: 0.72rem;
		font-style: italic;
		color: var(--pp-ink-3);
	}

	.spares-row {
		display: flex;
		gap: 0.3rem;
		overflow-x: auto;
		padding-bottom: 0.2rem;
	}

	.spare {
		flex: 0 0 auto;
		width: 3.2rem;
		margin: 0;
		border: 1px dashed var(--pp-edge-2);
		background: repeating-linear-gradient(
			135deg,
			var(--pp-paper),
			var(--pp-paper) 5px,
			rgba(0, 0, 0, 0.02) 5px,
			rgba(0, 0, 0, 0.02) 10px
		);
		display: flex;
		flex-direction: column;
		justify-content: space-between;
		padding: 0.25rem;
		color: var(--pp-ink-3);
	}

	.spare-title {
		font-size: 0.5rem;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.spare-count {
		font-size: 0.55rem;
		align-self: flex-end;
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
