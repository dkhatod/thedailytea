<script lang="ts">
	import PrimitiveArt from './primitives/Art.svelte';
	import Marks from './primitives/Marks.svelte';
	import Picture from './primitives/Picture.svelte';
	import Rule from './primitives/Rule.svelte';
	import Rows from './primitives/Rows.svelte';
	import Shape from './primitives/Shape.svelte';
	import Text from './primitives/Text.svelte';
	import './primitives/primitive.css';
	import type { Palette, Primitive as One } from './page-plan';
	import type { PrintedLineRange } from '../reader/printedPassage';

	interface Props {
		primitive: One;
		palette: Palette;
		eager?: boolean;
		interactive?: boolean;
		highlight?: PrintedLineRange[] | null;
	}

	let { primitive, palette, eager = false, interactive = false, highlight = null }: Props = $props();
</script>

{#if primitive.type === 'text'}
	<Text {primitive} {palette} {interactive} {highlight} />
{:else if primitive.type === 'picture'}
	<Picture {primitive} {palette} {eager} />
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
