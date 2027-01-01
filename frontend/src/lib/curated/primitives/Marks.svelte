<script lang="ts">
	/**
	 * A row of marks, one an episode of the series: those up to this one filled, the rest open
	 * (page kit §5, "previously"). The counts come from the plan; this draws them.
	 */
	import type { Palette, ReaderPrimitive } from '../page-plan';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
	}

	let { primitive, palette }: Props = $props();
	const drawn = $derived(drawingStyle(primitive));
</script>

<div
	class="curated-marks"
	data-primitive="marks"
	data-role={primitive.role}
	data-filled={primitive.marks_filled}
	data-of={primitive.marks_of}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
	style:color={palette.accent}
	aria-label={`${primitive.marks_filled} of ${primitive.marks_of}`}
>
	{#each Array.from({ length: primitive.marks_of ?? 0 }, (_, index) => index + 1) as mark (mark)}
		<span class="curated-mark" class:curated-mark-filled={mark <= (primitive.marks_filled ?? 0)}
		></span>
	{/each}
</div>
