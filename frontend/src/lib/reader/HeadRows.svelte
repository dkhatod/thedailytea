<script lang="ts">
	/**
	 * One placement's head: the attribution, the headline, the deck and the byline.
	 *
	 * Every number in it is the composer's, never a CSS constant. `measurePx` is the plan's
	 * `head.measure_px`: the head wraps at the width the composer measured, and the wrapper never
	 * exceeds its column, so a head placed in a narrower column cannot print into its neighbour.
	 * `linePx` is the plan's `head.line_px`, carried and never re-derived: `104 x 1.04 = 108.16`
	 * is the derivation that once drew four lines against a charged three. `boxPx` is
	 * `head.h_px`, the height the page charged, so the head's rows come out of the page's rows and
	 * no span grows to make room for them.
	 *
	 * The caller draws this component only where the placement prints head rows. A region that
	 * states a head the sheet does not print draws no wrapper at all: an empty wrapper carrying
	 * the region's measure and height pushed the body down by its charged rows and printed into
	 * the region below (2026-11-11 review, mixed-day a4 pages 2-7).
	 */
	interface Props {
		attribution: string | null;
		title: string;
		deck?: string | null;
		byline?: string | null;
		/** The headline's size: the plan's `head_px`, or the role's when the plan states none. */
		headPx: number;
		/** The line box the composer charged, or null when the plan states none. */
		linePx?: number | null;
		/** The head's whole box (`h_px`), or null. */
		boxPx?: number | null;
		/** The head's own measure, or null to use the column. */
		measurePx?: number | null;
		/** The role's leading, for a plan that states no line box. */
		leading: number;
		/** A brief's headline prints on one line of a fixed 16px, and starts at the top. */
		compact?: boolean;
		microPx: number;
	}

	let {
		attribution,
		title,
		deck,
		byline,
		headPx,
		linePx = null,
		boxPx = null,
		measurePx = null,
		leading,
		compact = false,
		microPx
	}: Props = $props();

	const box = $derived(
		[measurePx != null ? `width: ${measurePx}px` : '', boxPx != null ? `height: ${boxPx}px` : '']
			.filter(Boolean)
			.join('; ')
	);
	const lineHeight = $derived(linePx != null ? `${linePx}px` : compact ? '16px' : String(leading));
</script>

<div class="head-rows" class:compact style={box}>
	{#if attribution}
		<p
			class="font-label mt-1 tracking-[0.26em] text-(--accent) uppercase"
			style="font-size: {microPx}px;"
			data-attribution=""
		>
			{attribution}
		</p>
	{/if}
	{#if title}
		<!-- svelte-ignore a11y_no_noninteractive_tabindex (a headline is the keyboard handle for its article) -->
		<h3
			class="story-headline font-headline mt-1 font-bold"
			style="font-size: {headPx}px; line-height: {lineHeight};"
			tabindex="0"
		>
			{title}
		</h3>
	{/if}
	{#if deck}
		<p
			class="story-deck font-body mt-2 text-[17px] leading-[1.34] text-(--ink-soft) italic"
			data-deck=""
		>
			{deck}
		</p>
	{/if}
	{#if byline}
		<p
			class="story-byline font-label mt-2 border-t border-(--rule-faint) pt-1.5 tracking-[0.14em] text-(--muted) uppercase"
			style="font-size: {microPx}px;"
		>
			{byline}
		</p>
	{/if}
</div>

<style>
	/* The plan's measure is the head's; the column is still the hard edge. */
	.head-rows {
		max-width: 100%;
	}

	/* A compact brief's headline starts at the top: its row is one line of 16px. */
	.head-rows.compact .story-headline {
		margin-top: 0;
	}
</style>
