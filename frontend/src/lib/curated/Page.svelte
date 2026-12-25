<script lang="ts">
	/**
	 * One page of a page plan: the frozen frame, its stock or paper, and its
	 * primitives in document order (plan §2.9). The page is print: nothing in
	 * here is interactive (page kit §2).
	 */
	import { getContext } from 'svelte';
	import Primitive from './Primitive.svelte';
	import { PRINTED_PASSAGE_CONTEXT, highlightsForPrimitive, type PrintedPassage } from '../reader/printedPassage';
	import Filters from './primitives/Filters.svelte';
	import { faceVar } from './faces';
	import { ensureNativeFace, nativeStack } from './native-face';
	import {
		accentOn,
		matOn,
		mutedColour,
		orderedPrimitives,
		textColourOn,
		type Frame,
		type ReaderPage,
		type ReaderPagePlan,
		type ReaderPrimitive as Planned
	} from './page-plan';
	interface Props {
		page: ReaderPage;
		plan: ReaderPagePlan;
		frame: Frame;
		first?: boolean;
		interactive?: boolean;
		interactiveItems?: string[];
	}

	let { page, plan, frame, first = false, interactive = false, interactiveItems = [] }: Props = $props();

	const primitives = $derived(orderedPrimitives(plan, page));
	const printedPassage = getContext<(() => PrintedPassage | null) | undefined>(PRINTED_PASSAGE_CONTEXT);
	const passage = $derived(printedPassage?.() ?? null);

function pressable(primitive: Planned, sheet: boolean, items: string[]): boolean {
	if (!sheet) return false;
	if (primitive.page_ref) return true;
	const opens = primitive.open_item_id ?? primitive.item_id;
	return !!opens && items.includes(opens);
}
	const filters = $derived(
		primitives.map((one) => one.filter).filter((one): one is NonNullable<typeof one> => !!one)
	);
	$effect(() => ensureNativeFace(plan.native_face));
	const base = $derived(page.palette ?? plan.palette);
	const background = $derived(page.stock ? base.stock : base.paper);
	const palette = $derived.by(() => {
		const ink = textColourOn(base, background);
		return {
			...base,
			ink,
			soft: page.stock
				? base.muted_stock || mutedColour(ink)
				: base.soft || mutedColour(ink),
			accent: accentOn(base, background),
			mat: matOn(base, background),
			hair: (page.stock ? base.hair_stock : base.hair) ?? ink,
			mid: (page.stock ? base.mid_stock : base.mid) ?? ink,
			head: (page.stock ? base.head_stock : base.head) ?? ink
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
	style:--curated-accent={palette.accent}
	style:--curated-face-display={faceVar('display', page.section)}
	style:--curated-face-numeral={faceVar('numeral', page.section)}
	style:--curated-face-billing={faceVar('billing', page.section)}
	style:--curated-face-native={nativeStack(plan.native_face, page.section)}
	aria-label={`Page ${page.n}`}
>
	<Filters {filters} />
	{#each primitives as primitive, index (index)}
		<Primitive {primitive} {palette} editionId={plan.edition_id} eager={first} interactive={pressable(primitive, interactive, interactiveItems)} highlight={highlightsForPrimitive(passage, page.n, index)} />
	{/each}
</section>

<style>
	.curated-page {
		position: relative;
		flex: none;
		overflow: hidden;
		font-family: var(--curated-face-body);
		font-weight: 400;
		font-style: normal;
		font-kerning: normal;
		font-variant-ligatures: none;
		font-variant-numeric: normal;
		-webkit-font-smoothing: antialiased;
	}
</style>
