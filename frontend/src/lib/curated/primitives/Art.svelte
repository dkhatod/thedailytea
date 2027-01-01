<script lang="ts">
	/** A primitive type this reader does not know: the plan's words stand in its box. */
	import type { Palette, ReaderPrimitive } from '../page-plan';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
	}

	let { primitive, palette }: Props = $props();
</script>

<div
	class="curated-placeholder"
	data-primitive={primitive.type}
	data-role={primitive.role}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
	style:color={palette.soft}
>{primitive.alt ?? ''}</div>
