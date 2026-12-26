<script lang="ts">
	/**
	 * A list part: one whole line a row, each on its own baseline, in the block's type and colour
	 * (§5). The composer did not break a row, so neither does the reader.
	 */
	import { textTone, type Palette, type ReaderPrimitive } from '../page-plan';
	import { highlightLineRuns, type PrintedLineRange } from '../../reader/printedPassage';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
		highlight?: PrintedLineRange[] | null;
	}

	let { primitive, palette, highlight = null }: Props = $props();
	function runs(text: string, index: number) {
		return highlightLineRuns(text, highlight?.filter((range) => range.lineIndex === index));
	}
	const drawn = $derived(drawingStyle(primitive));
	const cut = $derived(primitive.cut ?? '');
	const colour = $derived(primitive.form?.fill_ink ?? palette[textTone(primitive)]);
</script>

<div
	class="curated-text curated-rows"
	data-primitive="rows"
	data-role={primitive.role}
	data-group={primitive.group_id ?? undefined}
	data-align={primitive.align ?? 'left'}
	data-item={primitive.item_id ?? undefined}
	data-cut={cut}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
	style:color={colour}
	style:font-family="'curated-{cut}', var(--curated-fallback, sans-serif)"
	style:font-size="{primitive.size_px ?? 0}px"
	style:text-align={primitive.align ?? 'left'}
>
	{#each primitive.lines ?? [] as line, index (index)}
		<span
			class="curated-line"
			class:curated-line--tail={Boolean(line.tail)}
			data-row={index}
			style:height="{primitive.line_px ?? 0}px"
			style:line-height="{primitive.line_px ?? 0}px"><span class="curated-row-text">{#each runs(line.text, index) as run, i (i)}{#if run.marked}<mark class="printed-passage" tabindex="-1">{run.text}</mark>{:else}{run.text}{/if}{/each}</span>{#if line.tail}<span class="curated-row-tail">{line.tail}</span>{/if}</span
		>
	{/each}
</div>
