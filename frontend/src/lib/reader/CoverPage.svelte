<script lang="ts">
	/**
	 * The Magazine front cover (docs/reader-rebuild-design.md (Layout and opening)).
	 *
	 * It is a leaf before page 1, not a page: it carries no number and is not in
	 * the tab strip. Its grid is made of real miniatures drawn by the same
	 * renderer, so the cover can never disagree with the edition.
	 */
	import type { DrawnPage } from '../layout/page';
	import type { Edition, PageBox } from '../layout/types';
	import { formatLongDate } from '../layout/format';
	import Sheet from './Sheet.svelte';
	import type { PagePlan } from '../curated/page-plan';
	import { coverLayout } from './coverLayout';

	interface Props {
		edition: Edition;
		pages: DrawnPage[];
		pageSize: { w: number; h: number };
		grid: PageBox;
		onOpen: (index: number, el: HTMLElement) => void;
		/** The edition's page plan, when the curated engine composed it (ADR-0089 §7). */
		plan?: PagePlan | null;
	}

	let { edition, pages, pageSize, grid, onOpen, plan = null }: Props = $props();

	/**
	 * The cover's columns, margins, and scroll mode are solved, not chosen
	 * (coverLayout.ts): fit every page first, shrink the margins when the
	 * paper grows, and only then let the grid scroll.
	 */
	const layout = $derived(coverLayout(pageSize.w, pageSize.h, pages.length));
	const rows = $derived(layout.rows);
	const thumbWidth = $derived(layout.thumbW);
	const thumbScale = $derived(thumbWidth / pageSize.w);

	const sectionName = (key: string) =>
		edition.layout.sections.find((section) => section.key === key)?.title ?? key;

	const columns = $derived(grid.columns);
	const gutter = $derived(grid.gutter_px);
	const rowCount = $derived(grid.rows);
	const rowPx = $derived(grid.row_px);
</script>

<div class="cover sheet" style="width: {pageSize.w}px; height: {pageSize.h}px; padding: 0;">
	<div class="cover-inner" style="padding: 0 {layout.pad}px;">
		<header class="cover-head" style="height: {layout.head}px;">
			<p class="cover-kicker">A finite paper</p>
			<h1 class="cover-name">{edition.paperName}</h1>
			<p class="cover-meta">
				No. {edition.number} · {formatLongDate(edition.localDate)}
			</p>
			<div class="cover-rule" aria-hidden="true"></div>
			<p class="cover-title">{pages.length} {pages.length === 1 ? 'page' : 'pages'} · Tap a page to open it</p>
		</header>

		<div
			class="cover-grid"
			class:is-scroll={layout.scroll}
			data-cover-grid={layout.scroll || undefined}
			style="grid-template-columns: repeat({layout.columns}, 1fr);
				grid-template-rows: {layout.scroll
					? `repeat(${rows}, ${layout.rowH}px)`
					: `repeat(${rows}, minmax(0, 1fr))`};
				gap: {layout.gap}px;"
			aria-label="Contents"
		>
			{#each pages as page, index (page.key)}
				<button
					type="button"
					class="thumb"
					onclick={(event) => onOpen(index, event.currentTarget)}
					aria-label="Open {page.key}, {sectionName(page.sectionKey)}"
				>
					<span class="thumb-frame" style="--cover-sheet: sheet-{page.key}; width: {thumbWidth}px; height: {thumbWidth * (pageSize.h / pageSize.w)}px;">
						<span
							class="mini"
							aria-hidden="true"
							inert
							style="width: {pageSize.w}px; height: {pageSize.h}px; transform: scale({thumbScale});"
						>
							<Sheet
								{page}
								{plan}
								{edition}
								width={pageSize.w}
								height={pageSize.h}
								x={0}
								y={0}
								sectionTitle={sectionName(page.sectionKey)}
							/>
						</span>
					</span>
					<span class="thumb-id">{page.key}</span>
				</button>
			{/each}
		</div>

		<p class="cover-foot" style="height: {layout.foot}px;">Turn the cover to begin</p>
	</div>
</div>

<style>
	:global(html[data-vt-cover-zoom]) .thumb-frame {
		view-transition-name: var(--cover-sheet);
	}
	.cover {
		overflow: hidden;
		border-radius: 2px;
		box-shadow:
			0 26px 60px rgb(0 0 0 / 0.55),
			0 3px 10px rgb(0 0 0 / 0.35);
	}
	.cover-inner {
		display: flex;
		flex-direction: column;
		height: 100%;
	}
	.cover-head {
		display: flex;
		flex-direction: column;
		justify-content: flex-end;
		padding-bottom: 18px;
	}
	.cover-kicker {
		margin: 0 0 8px;
		color: var(--muted);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 9px;
		font-weight: 650;
		letter-spacing: 0.26em;
		text-transform: uppercase;
	}
	.cover-name {
		margin: 0;
		font-family: var(--font-masthead);
		font-size: 58px;
		font-weight: 400;
		line-height: 0.98;
		letter-spacing: -0.01em;
		color: var(--ink);
	}
	.cover-meta {
		margin: 10px 0 0;
		color: var(--ink-soft);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 10px;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.cover-rule {
		height: 2px;
		margin: 14px 0 9px;
		border-top: 3px double var(--rule-strong);
		border-bottom: 1px solid var(--rule);
	}
	.cover-title {
		margin: 0;
		color: var(--muted);
		font-family: var(--font-headline);
		font-size: 12px;
		font-style: italic;
	}
	.cover-grid {
		display: grid;
		align-items: center;
		justify-items: center;
		flex: 1;
		min-height: 0;
	}
	/* The scroll fallback: rows keep the solved height and the grid scrolls
		instead of shrinking them below the readable minimum. */
	.cover-grid.is-scroll {
		overflow-y: auto;
		align-content: start;
		scrollbar-width: thin;
	}
	.thumb {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 6px;
		margin: 0;
		padding: 0;
		border: 0;
		background: none;
		color: inherit;
		font: inherit;
		cursor: pointer;
		border-radius: 3px;
	}
	.thumb-frame {
		position: relative;
		display: block;
		overflow: hidden;
		background: var(--paper);
		border: 1px solid var(--rule);
		box-shadow: 0 3px 8px rgb(0 0 0 / 0.14);
		transition:
			outline-color 140ms ease,
			transform 160ms ease,
			box-shadow 160ms ease;
		outline: 2px solid transparent;
		outline-offset: 2px;
	}
	.mini {
		position: absolute;
		top: 0;
		left: 0;
		transform-origin: 0 0;
		pointer-events: none;
	}
	.thumb:hover .thumb-frame,
	.thumb:focus-visible .thumb-frame {
		outline-color: var(--rule-strong);
		transform: translateY(-2px);
		box-shadow: 0 8px 18px rgb(0 0 0 / 0.22);
	}
	.thumb-id {
		color: var(--ink-soft);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 9px;
		font-weight: 650;
		letter-spacing: 0.16em;
		text-align: center;
	}
	.cover-foot {
		display: flex;
		align-items: center;
		justify-content: center;
		margin: 0;
		color: var(--muted);
		font-family: system-ui, -apple-system, sans-serif;
		font-size: 9px;
		font-weight: 600;
		letter-spacing: 0.18em;
		text-transform: uppercase;
	}
	.cover :focus-visible {
		outline-color: var(--accent);
	}
	@media (prefers-reduced-motion: reduce) {
		.thumb-frame {
			transition: none;
		}
	}
</style>
