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
	import PlacedSheet from './PlacedSheet.svelte';

	interface Props {
		edition: Edition;
		pages: DrawnPage[];
		pageSize: { w: number; h: number };
		grid: PageBox;
		onOpen: (index: number) => void;
	}

	let { edition, pages, pageSize, grid, onOpen }: Props = $props();

	const COLUMNS = 3;
	const GAP = 16;
	const PAD = 38;
	const HEAD = 190;
	const FOOT = 38;

	const rows = $derived(Math.max(1, Math.ceil(pages.length / COLUMNS)));
	const innerWidth = $derived(pageSize.w - PAD * 2);
	const innerHeight = $derived(pageSize.h - HEAD - FOOT);
	// Rows share the card evenly, so the contents fill the cover instead of
	// clustering at the top of it.
	const cellWidth = $derived((innerWidth - GAP * (COLUMNS - 1)) / COLUMNS);
	const cellHeight = $derived((innerHeight - GAP * (rows - 1)) / rows);
	const thumbWidth = $derived(
		Math.max(1, Math.min(cellWidth, cellHeight * (pageSize.w / pageSize.h)))
	);
	const thumbScale = $derived(thumbWidth / pageSize.w);

	const sectionName = (key: string) =>
		edition.layout.sections.find((section) => section.key === key)?.title ?? key;

	const columns = $derived(grid.columns);
	const gutter = $derived(grid.gutter_px);
	const rowCount = $derived(grid.rows);
	const rowPx = $derived(grid.row_px);
</script>

<div class="cover sheet" style="width: {pageSize.w}px; height: {pageSize.h}px; padding: 0;">
	<div class="cover-inner" style="padding: 0 {PAD}px;">
		<header class="cover-head" style="height: {HEAD}px;">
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
			style="grid-template-columns: repeat({COLUMNS}, 1fr); grid-template-rows: repeat({rows}, minmax(0, 1fr)); gap: {GAP}px;"
			aria-label="Contents"
		>
			{#each pages as page, index (page.key)}
				<button
					type="button"
					class="thumb"
					onclick={() => onOpen(index)}
					aria-label="Open {page.key}, {sectionName(page.sectionKey)}"
				>
					<span class="thumb-frame" style="width: {thumbWidth}px; height: {thumbWidth * (pageSize.h / pageSize.w)}px;">
						<span
							class="mini"
							aria-hidden="true"
							inert
							style="width: {pageSize.w}px; height: {pageSize.h}px; transform: scale({thumbScale});"
						>
							<PlacedSheet
								{page}
								{edition}
								width={pageSize.w}
								height={pageSize.h}
								columns={columns}
								gutter={gutter}
								rows={rowCount}
								rowPx={rowPx}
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

		<p class="cover-foot" style="height: {FOOT}px;">Turn the cover to begin</p>
	</div>
</div>

<style>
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
