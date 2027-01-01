<script lang="ts">
	/**
	 * The curated edition as print: one plan page per A4 sheet, in the print palette
	 * (page kit §6, ADR-0089 §7).
	 *
	 * Print is a separate output, not a style of the screen: the sheet is the plan's own
	 * frame at 96 dpi, so 794 × 1123 px maps to A4 at 100% and nothing reflows or rescales
	 * between what was measured and what is inked. The palette is the plan's `print_palette`
	 * (white stock, black ink), so a screen's stock colour never reaches paper.
	 */
	import type { Snippet } from 'svelte';
	import Page from './Page.svelte';
	import { frameOf, type ReaderPagePlan } from './page-plan';
	import CreditLine from '../layout/CreditLine.svelte';
	import type { Credit } from '../layout/credits';

	interface Props {
		plan: ReaderPagePlan;
		credits?: readonly Credit[];
		foot?: Snippet;
	}

	let { plan, credits = [], foot }: Props = $props();

	const frame = $derived(frameOf(plan));
	// A plan composed before print stated its palette still prints the colours the
	// reader saw: no second white is invented here (SECOND-LOOK.md's hard-code test).
	const printed = $derived({ ...plan, palette: plan.print_palette ?? plan.palette });
</script>

<div class="curated-print">
	{#each plan.pages as page, index (page.n)}
		<div
			class="curated-print-sheet"
			style:width="{frame.width_px}px"
			style:height="{frame.height_px}px"
		>
			<Page {page} plan={printed} {frame} />
			{#if index === plan.pages.length - 1 && (credits.length > 0 || foot)}
				<div class="curated-print-foot" style:color={printed.palette.ink}>
					{#if credits.length > 0}
						<div class="curated-print-credit">
							<CreditLine {credits} compact />
						</div>
					{/if}
					{#if foot}
						<div class="curated-print-stamp">{@render foot()}</div>
					{/if}
				</div>
			{/if}
		</div>
	{/each}
</div>

<style>
	.curated-print {
		display: block;
	}
	.curated-print-sheet {
		position: relative;
		overflow: hidden;
		/* One sheet per page both on screen (a preview of the output) and on paper. */
		break-after: page;
		page-break-after: always;
	}
	.curated-print-sheet:last-child {
		break-after: auto;
		page-break-after: auto;
	}
	.curated-print-foot {
		/* why: 29px foot band clears the 30px cover/back inset and body flow foot on the last sheet · credit */
		position: absolute;
		left: 0;
		right: 0;
		bottom: 0;
		box-sizing: border-box;
		max-height: 29px;
		padding: 3px 24px;
		overflow: hidden;
		display: flex;
		align-items: flex-end;
		justify-content: space-between;
		gap: 12px;
		font-size: 9px;
		line-height: 1.2;
	}
	.curated-print-credit {
		max-width: 55%;
		overflow: hidden;
		font-size: inherit;
		line-height: inherit;
	}
	.curated-print-credit :global(.credit-line) {
		margin: 0;
		color: inherit;
		font-size: inherit;
		line-height: inherit;
	}
	.curated-print-stamp {
		max-width: 45%;
		max-height: 23px;
		overflow: hidden;
		text-align: right;
	}
	.curated-print-stamp :global(.edition-stamp.is-compact) {
		margin: 0;
		padding: 0;
		border: 0;
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		gap: 0 6px;
		color: inherit;
		font-size: 7px;
		line-height: 1.25;
	}
	.curated-print-stamp :global(.stamp-head),
	.curated-print-stamp :global(.stamp-meta),
	.curated-print-stamp :global(.stamp-reasons) {
		display: none;
	}
	.curated-print-stamp :global(.stamp-artifact),
	.curated-print-stamp :global(.stamp-recipe) {
		margin: 0;
		white-space: nowrap;
	}
	.curated-print-stamp :global(.stamp-key) {
		color: inherit;
		font-size: inherit;
		letter-spacing: 0.06em;
		opacity: 0.7;
	}
</style>
