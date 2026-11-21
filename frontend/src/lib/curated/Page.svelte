<script lang="ts">
	/**
	 * One page of a page plan: the frozen frame, its stock or paper, and its
	 * primitives in document order (plan §2.9). The page is print: nothing in
	 * here is interactive (page kit §2).
	 */
	import Primitive from './Primitive.svelte';
	import {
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
	// The stock may be light or dark, so the page asks the palette which ink
	// reads on it (page kit §6); everywhere else it is the paper's ink. The muted
	// ink is that same ink at lower strength, so a summary mutes on paper or stock.
	const palette = $derived.by(() => {
		const ink = textColourOn(plan.palette, background);
		return { ...plan.palette, ink, soft: mutedColour(ink) };
	});
</script>

<section
	class="curated-page"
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
