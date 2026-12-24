<script lang="ts">
	/** One rule or line: a box of the plan's own rule tone, one pixel of ink (page kit §6). */
	import { ruleTone, type Palette, type ReaderPrimitive } from '../page-plan';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
	}

	let { primitive, palette }: Props = $props();
	const drawn = $derived(drawingStyle(primitive));
</script>

<div
	class="curated-rule"
	data-primitive={primitive.type}
	data-role={primitive.role}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
	style:background={palette[ruleTone(primitive)]}
></div>
