<script lang="ts">
	/**
	 * One page of a page plan: the frozen frame, its stock or paper, and its
	 * primitives in document order (plan §2.9). The page is print: nothing in
	 * here is interactive (page kit §2).
	 */
	import Primitive from './Primitive.svelte';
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
		/** The first sheet: its pictures load eagerly, so a reader never sees an empty frame. */
		first?: boolean;
		/** Whether this sheet is the surface a reader presses: print and the plan viewer are not. */
		interactive?: boolean;
		interactiveItems?: string[];
	}

	let { page, plan, frame, first = false, interactive = false, interactiveItems = [] }: Props = $props();

	const primitives = $derived(orderedPrimitives(plan, page));

/**
 * Whether a primitive can be pressed: it opens an item this edition prints, or it turns the
 * reader to a page the paper prints.
 *
 * A pressable sheet is the reader's alone: the printed page and the plan viewer draw every
 * page as print (`page kit §2`), so they offer no control. On the reader's sheet an item is
 * gated by the edition's own items, so a press never lands nowhere; a page number is always a
 * page this reader mounted.
 */
function pressable(primitive: Planned, sheet: boolean, items: string[]): boolean {
	if (!sheet) return false;
	if (primitive.page_ref) return true;
	const opens = primitive.open_item_id ?? primitive.item_id;
	return !!opens && items.includes(opens);
}
	// Every tone treatment this page draws, once: the filters are a page document, not a
	// primitive's, because two primitives may share one treatment (ADR-0122 item 5).
	const filters = $derived(
		primitives.map((one) => one.filter).filter((one): one is NonNullable<typeof one> => !!one)
	);
	// The edition's own Mincho, when the plan carries one: a Japanese title is one hand
	// (art-direction §8). The face is document-wide, so the plan's pages share it.
	$effect(() => ensureNativeFace(plan.native_face));
	// A department may state its own Look on a page; the plan still carries every colour.
	const base = $derived(page.palette ?? plan.palette);
	const background = $derived(page.stock ? base.stock : base.paper);
	// The stock may be light or dark, so the page asks the palette which ink and which
	// accent read on it (page kit §6, ADR-0088 §6c): the light gold stays on the cover's
	// dark stock and the sheet takes its own deeper gold. The muted ink is the plan's own
	// `soft` on the paper and `muted_stock` on the stock, so a critic can measure both; a
	// plan stored before those fields existed still gets the reader's own mute.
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
			// the three rule tones are data (D12): the page's ground picks the sheet's own
			// mix or the stock's, so the hierarchy reads on both without a per-page override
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
		<Primitive {primitive} {palette} eager={first} interactive={pressable(primitive, interactive, interactiveItems)} />
	{/each}
</section>

<style>
	.curated-page {
		position: relative;
		flex: none;
		overflow: hidden;
		/* The house hand's body face, from the style's own rows (`faces.json`). */
		font-family: var(--curated-face-body);
		font-weight: 400;
		font-style: normal;
		font-kerning: normal;
		font-variant-ligatures: none;
		font-variant-numeric: normal;
		-webkit-font-smoothing: antialiased;
	}
</style>
