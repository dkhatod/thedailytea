<script lang="ts">
	/**
	 * One primitive of the page plan, drawn as its own type (ADR-0122 item 8): the dispatcher.
	 *
	 * One component per primitive type — text, picture, shape, rule, marks, rows — so an art move
	 * is a field a type draws, never a new branch here. The drawing vocabulary (order, transform,
	 * alpha, blend, clip, treatment) is applied by each type to its own root, from the plan's
	 * values: `drawing.ts` turns them into CSS, and a primitive that states none is the page it
	 * always was.
	 */
	import PrimitiveArt from './primitives/Art.svelte';
	import Marks from './primitives/Marks.svelte';
	import Picture from './primitives/Picture.svelte';
	import Rule from './primitives/Rule.svelte';
	import Rows from './primitives/Rows.svelte';
	import Shape from './primitives/Shape.svelte';
	import Text from './primitives/Text.svelte';
	import './primitives/primitive.css';
	import type { Palette, ReaderPrimitive as One } from './page-plan';
	import type { PrintedLineRange } from '../reader/printedPassage';
	interface Props {
		primitive: One;
		palette: Palette;
		editionId?: string | null;
		eager?: boolean;
		interactive?: boolean;
		highlight?: PrintedLineRange[] | null;
	}

	let {
		primitive,
		palette,
		editionId = null,
		eager = false,
		interactive = false,
		highlight = null
	}: Props = $props();
</script>

{#if primitive.type === 'text'}
	<Text {primitive} {palette} {interactive} {highlight} />
{:else if primitive.type === 'picture'}
	<Picture {primitive} {palette} {editionId} {eager} />
{:else if primitive.type === 'shape'}
	<Shape {primitive} {palette} />
{:else if primitive.type === 'line' || primitive.type === 'rule'}
	<Rule {primitive} {palette} />
{:else if primitive.type === 'marks'}
	<Marks {primitive} {palette} />
{:else if primitive.type === 'rows'}
	<Rows {primitive} {palette} {highlight} />
{:else}
	<PrimitiveArt {primitive} {palette} />
{/if}
