<script lang="ts">
	import type { Snippet } from 'svelte';
	import Page from './Page.svelte';
	import { impose, PAGES_PER_SHEET } from './imposition';
	import { frameOf, type ReaderPagePlan } from './page-plan';

	interface Props {
		plan: ReaderPagePlan;
		foot?: Snippet;
	}

	let { plan, foot }: Props = $props();

	const frame = $derived(frameOf(plan));
	const printed = $derived({ ...plan, palette: plan.print_palette ?? plan.palette });
	const sheet = $derived(impose(plan.pages.slice(0, PAGES_PER_SHEET)));
</script>

<div class="home-print">
	<div
		class="home-print-sheet"
		role="img"
		aria-label="Eight-page single-sheet fold imprint"
		style:width="{sheet.sheet_size.width_px}px"
		style:height="{sheet.sheet_size.height_px}px"
	>
		{#each sheet.placements as placement (placement.booklet_page)}
			<div
				class="home-print-panel"
				data-booklet-page={placement.booklet_page}
				data-row={placement.row}
				data-column={placement.column}
				data-rotation={placement.rotation_deg}
				data-blank={placement.blank ? 'true' : 'false'}
				aria-label={placement.blank ? 'Blank panel' : undefined}
				style:left="{placement.cell.x_px}px"
				style:top="{placement.cell.y_px}px"
				style:width="{placement.cell.w_px}px"
				style:height="{placement.cell.h_px}px"
			>
				<div
					class="home-print-orient"
					style:transform="rotate({placement.rotation_deg}deg)"
				>
					{#if placement.page}
						<div
							class="home-print-page"
							style:left="{placement.page_box.x_px - placement.cell.x_px}px"
							style:top="{placement.page_box.y_px - placement.cell.y_px}px"
							style:width="{placement.page_box.w_px}px"
							style:height="{placement.page_box.h_px}px"
						>
							<div
								class="home-print-scale"
								style:width="{frame.width_px}px"
								style:height="{frame.height_px}px"
								style:transform="scale({sheet.page_scale})"
							>
								<Page page={placement.page} plan={printed} {frame} first />
							</div>
						</div>
					{/if}
					<span
						class="home-print-number"
						style:left="{placement.safe_box.x_px - placement.cell.x_px}px"
						style:bottom="{placement.cell.y_px +
							placement.cell.h_px -
							(placement.safe_box.y_px + placement.safe_box.h_px)}px"
						aria-hidden="true">P{placement.booklet_page}</span
					>
				</div>
			</div>
		{/each}
		{#each sheet.fold_x_px as x (x)}
			<div class="home-print-fold" data-fold="column" style:left="{x}px" aria-hidden="true"></div>
		{/each}
		<div
			class="home-print-fold"
			data-fold="row"
			style:top="{sheet.fold_y_px}px"
			aria-hidden="true"
		></div>
		<div
			class="home-print-cut"
			data-cut="centre"
			style:left="{sheet.cut.x_start_px}px"
			style:top="{sheet.cut.y_px}px"
			style:width="{sheet.cut.x_end_px - sheet.cut.x_start_px}px"
			aria-hidden="true"
		></div>
		{#if foot}<div class="home-print-stamp">{@render foot()}</div>{/if}
	</div>
</div>

<style>
	.home-print {
		display: block;
	}
	.home-print-sheet {
		position: relative;
		overflow: hidden;
		background: #fff;
		break-after: auto;
		page-break-after: auto;
		-webkit-print-color-adjust: exact;
		print-color-adjust: exact;
	}
	.home-print-panel {
		position: absolute;
		overflow: hidden;
	}
	.home-print-orient {
		position: absolute;
		inset: 0;
		transform-origin: center;
	}
	.home-print-page {
		position: absolute;
		overflow: hidden;
	}
	.home-print-scale {
		position: absolute;
		inset: 0;
		transform-origin: top left;
	}
	.home-print-number {
		position: absolute;
		font: 7px/1 ui-monospace, monospace;
		letter-spacing: 0.02em;
		color: #777;
	}
	.home-print-fold {
		position: absolute;
		pointer-events: none;
	}
	.home-print-fold[data-fold='column'] {
		top: 0;
		bottom: 0;
		width: 0;
		border-left: 1px dashed #a9a9a9;
	}
	.home-print-fold[data-fold='row'] {
		left: 0;
		right: 0;
		height: 0;
		border-top: 1px dashed #a9a9a9;
	}
	.home-print-cut {
		position: absolute;
		height: 0;
		border-top: 1px solid #2b2b2b;
		pointer-events: none;
	}
	.home-print-stamp {
		position: absolute;
		right: 6px;
		bottom: 4px;
		z-index: 2;
		max-width: 260px;
		max-height: 18px;
		overflow: hidden;
		padding: 1px 4px;
		background: rgb(255 255 255 / 0.9);
		color: #111;
		text-align: right;
	}
	.home-print-stamp :global(.edition-stamp.is-compact) {
		margin: 0;
		padding: 0;
		border: 0;
		display: flex;
		gap: 0 6px;
		color: inherit;
		font-size: 6.5px;
		line-height: 1.2;
	}
	.home-print-stamp :global(.stamp-head),
	.home-print-stamp :global(.stamp-meta),
	.home-print-stamp :global(.stamp-reasons) {
		display: none;
	}
	.home-print-stamp :global(.stamp-artifact),
	.home-print-stamp :global(.stamp-recipe) {
		margin: 0;
		white-space: nowrap;
	}
	.home-print-stamp :global(.stamp-key) {
		color: inherit;
		font-size: inherit;
		letter-spacing: 0.06em;
		opacity: 0.7;
	}
	@media print {
		@page home-zine {
			size: A4 landscape;
			margin: 0;
		}
		.home-print-sheet {
			page: home-zine;
			margin: 0;
		}
	}
</style>
