<script lang="ts">
	/**
	 * One shape primitive: a path, a circle, an arc or a polygon (ADR-0122 item 1).
	 *
	 * Every mark is measured in the primitive's own box, so this draws coordinates and resolves
	 * one palette slot — nothing else. A shape that states a data series can hold many marks
	 * (a vinyl's grooves, a chart's bars); they are one primitive and one `<svg>`.
	 *
	 * Decorative by construction: the plan states no words here, so the element is `aria-hidden`
	 * and a screen reader reads the page's type, never a groove (D217).
	 */
	import type { Palette, ReaderPrimitive, ShapeGeometry } from '../page-plan';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
	}

	let { primitive, palette }: Props = $props();
	const drawn = $derived(drawingStyle(primitive));

	function ink(mark: ShapeGeometry): string {
		const hex = mark.fill_hex ?? mark.stroke_hex;
		if (hex) return hex;
		const tone = mark.fill ?? mark.stroke ?? 'ink';
		return palette[tone] ?? palette.ink;
	}
</script>

<svg
	class="curated-shape"
	aria-hidden="true"
	data-primitive="shape"
	data-role={primitive.role}
	data-group={primitive.group_id ?? undefined}
	width={primitive.w_px}
	height={primitive.h_px}
	viewBox={`0 0 ${primitive.w_px} ${primitive.h_px}`}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
>
	{#each primitive.shape ?? [] as mark, index (index)}
		{#if mark.kind === 'circle'}
			<circle
				cx={mark.cx ?? 0}
				cy={mark.cy ?? 0}
				r={mark.r ?? 0}
				fill={mark.fill || mark.fill_hex ? ink(mark) : 'none'}
				stroke={mark.stroke || mark.stroke_hex ? ink(mark) : 'none'}
				stroke-width={mark.stroke_px ?? 0}
				opacity={mark.opacity ?? 1}
			/>
		{:else if mark.kind === 'polygon'}
			<polygon
				points={(mark.points ?? []).map((one) => `${one[0]},${one[1]}`).join(' ')}
				fill={mark.fill || mark.fill_hex ? ink(mark) : 'none'}
				stroke={mark.stroke || mark.stroke_hex ? ink(mark) : 'none'}
				stroke-width={mark.stroke_px ?? 0}
				opacity={mark.opacity ?? 1}
			/>
		{:else if mark.kind === 'arc'}
			<path d={arc(mark)} fill="none" stroke={ink(mark)} stroke-width={mark.stroke_px ?? 0} />
		{:else}
			<path
				d={mark.d ?? ''}
				fill={mark.fill || mark.fill_hex ? ink(mark) : 'none'}
				stroke={mark.stroke || mark.stroke_hex ? ink(mark) : 'none'}
				stroke-width={mark.stroke_px ?? 0}
				opacity={mark.opacity ?? 1}
			/>
		{/if}
	{/each}
</svg>

<script module lang="ts">
	/** An arc as one SVG path: from its start angle, sweeping clockwise by its own sweep. */
	export function arc(mark: ShapeGeometry): string {
		const cx = mark.cx ?? 0;
		const cy = mark.cy ?? 0;
		const r = mark.r ?? 0;
		const start = ((mark.start_deg ?? 0) * Math.PI) / 180;
		const sweep = ((mark.sweep_deg ?? 0) * Math.PI) / 180;
		const x0 = cx + r * Math.cos(start);
		const y0 = cy + r * Math.sin(start);
		const x1 = cx + r * Math.cos(start + sweep);
		const y1 = cy + r * Math.sin(start + sweep);
		const large = Math.abs(mark.sweep_deg ?? 0) > 180 ? 1 : 0;
		const turn = (mark.sweep_deg ?? 0) > 0 ? 1 : 0;
		return `M ${x0} ${y0} A ${r} ${r} 0 ${large} ${turn} ${x1} ${y1}`;
	}
</script>
