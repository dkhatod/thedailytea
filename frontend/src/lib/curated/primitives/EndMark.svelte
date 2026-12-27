<script lang="ts">
	import type { ReaderPrimitive } from '../page-plan';

	interface Props {
		primitive: ReaderPrimitive;
		colour: string;
	}

	let { primitive, colour }: Props = $props();
</script>

{#if primitive.end_mark}
	<span
		class="curated-end-mark"
		class:curated-end-mark-circle={primitive.end_mark.shape === 'circle'}
		class:curated-end-mark-diamond={primitive.end_mark.shape === 'diamond'}
		aria-hidden="true"
		style:left="{primitive.x_px +
			(primitive.lines?.[primitive.lines.length - 1]?.width_px ?? 0) +
			(primitive.end_mark.gap_px ?? 8)}px"
		style:top="{primitive.y_px + primitive.h_px - (primitive.line_px ?? 0)}px"
		style:width="{primitive.end_mark.size_px}px"
		style:height="{primitive.end_mark.size_px}px"
		style:background="var(--curated-{primitive.end_mark.tone ?? 'accent'}, {colour})"
	></span>
{/if}
