<script lang="ts">
	/**
	 * One page of a page plan: the frozen frame, its stock or paper, and its
	 * primitives in document order (plan §2.9). The page is print: nothing in
	 * here is interactive (page kit §2).
	 */
	import Primitive from './Primitive.svelte';
	import {
		accentOn,
		matOn,
		mutedColour,
		orderedPrimitives,
		textColourOn,
		type Frame,
		type Page,
		type PagePlan
	} from './page-plan';

	interface Props {
		page: Page;
		plan: PagePlan;
		frame: Frame;
		/** The first sheet: its pictures load eagerly, so a reader never sees an empty frame. */
		first?: boolean;
		interactiveItems?: string[];
	}

	let { page, plan, frame, first = false, interactiveItems = [] }: Props = $props();

	const primitives = $derived(orderedPrimitives(plan, page));
	const background = $derived(page.stock ? plan.palette.stock : plan.palette.paper);
	// The stock may be light or dark, so the page asks the palette which ink and which
	// accent read on it (page kit §6, ADR-0088 §6c): the light gold stays on the cover's
	// dark stock and the sheet takes its own deeper gold. The muted ink is the plan's own
	// `soft` on the paper and `muted_stock` on the stock, so a critic can measure both; a
	// plan stored before those fields existed still gets the reader's own mute.
	const palette = $derived.by(() => {
		const ink = textColourOn(plan.palette, background);
		return {
			...plan.palette,
			ink,
			soft: page.stock
				? plan.palette.muted_stock || mutedColour(ink)
				: plan.palette.soft || mutedColour(ink),
			accent: accentOn(plan.palette, background),
			mat: matOn(plan.palette, background),
			// the three rule tones are data (D12): the page's ground picks the sheet's own
			// mix or the stock's, so the hierarchy reads on both without a per-page override
			hair: (page.stock ? plan.palette.hair_stock : plan.palette.hair) ?? ink,
			mid: (page.stock ? plan.palette.mid_stock : plan.palette.mid) ?? ink,
			head: (page.stock ? plan.palette.head_stock : plan.palette.head) ?? ink
		};
	});
</script>

<section
	class="curated-page"
	data-frame={`${plan.frame_id}-${page.n}`}
	data-page={page.n}
	data-role={page.role}
	class:curated-page--stock={page.stock}
	style:width="{frame.width_px}px"
	style:height="{frame.height_px}px"
	style:background={background}
	aria-label={`Page ${page.n}`}
>
	{#each primitives as primitive, index (index)}
		<Primitive {primitive} {palette} eager={first} interactive={!!primitive.item_id && interactiveItems.includes(primitive.item_id)} />
	{/each}
</section>

<style>
	.curated-page {
		position: relative;
		flex: none;
		overflow: hidden;
		font-family: 'curated-newsreader-400-opsz16';
		font-weight: 400;
		font-style: normal;
		font-kerning: normal;
		font-variant-ligatures: none;
		font-variant-numeric: normal;
		-webkit-font-smoothing: antialiased;
	}
</style>
