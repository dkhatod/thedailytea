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
	import Page from './Page.svelte';
	import { frameOf, type ReaderPagePlan } from './page-plan';
	import CreditLine from '../layout/CreditLine.svelte';
	import type { Credit } from '../layout/credits';

	interface Props {
		plan: ReaderPagePlan;
		credits?: readonly Credit[];
	}

	let { plan, credits = [] }: Props = $props();

	const frame = $derived(frameOf(plan));
	// A plan composed before print stated its palette still prints the colours the
	// reader saw: no second white is invented here (SECOND-LOOK.md's hard-code test).
	const printed = $derived({ ...plan, palette: plan.print_palette ?? plan.palette });
</script>

<div class="curated-print">
	{#each plan.pages as page (page.n)}
		<div
			class="curated-print-sheet"
			style:width="{frame.width_px}px"
			style:height="{frame.height_px}px"
		>
			<Page {page} plan={printed} {frame} />
		</div>
	{/each}
	{#if credits.length > 0}
		<div class="curated-print-credit"><CreditLine {credits} /></div>
	{/if}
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
</style>
