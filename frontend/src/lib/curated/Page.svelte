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
	import { faceVar, PAGE_FACE_ROLES } from './faces';
	import { ensureNativeFace, nativeStack } from './native-face';
	import {
		orderedPrimitives,
		type Frame,
		type ReaderPage,
		type ReaderPagePlan,
		type ReaderPrimitive as Planned
	} from './page-plan';
	import { PAPER_TONE_CONTEXT, resolvePagePaint, type PaperToneReader } from '../reader/paperTone';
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
	const paperTone = getContext<PaperToneReader | undefined>(PAPER_TONE_CONTEXT);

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
	const paint = $derived(resolvePagePaint(base, Boolean(page.stock), paperTone?.()));
	const background = $derived(paint.background);
	const palette = $derived(paint.palette);
	const faceStyles = $derived(
		PAGE_FACE_ROLES.map((role) =>
			role === 'native'
				? `--curated-face-native: ${nativeStack(plan.native_face, page.section)};`
				: `--curated-face-${role}: ${faceVar(role, page.section)};`
		).join(' ')
	);
	const pageStyle = $derived(
		`width: ${frame.width_px}px; height: ${frame.height_px}px; background: ${background}; --curated-accent: ${palette.accent}; ${faceStyles}`
	);
</script>

<section
	class="curated-page"
	data-frame={`${plan.frame_id}-${page.n}`}
	data-page={page.n}
	data-role={page.role}
	data-style={plan.style_id}
	class:curated-page--stock={page.stock}
	aria-label={`Page ${page.n}`}
	style={pageStyle}
>
	<Filters {filters} />
	{#each primitives as primitive, index (index)}
		<Primitive {primitive} {palette} editionId={plan.edition_id} eager={first} interactive={pressable(primitive, interactive, interactiveItems)} highlight={highlightsForPrimitive(passage, page.n, index)} />
	{/each}
</section>

<style>
	.curated-page {
		position: relative;
		isolation: isolate;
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
