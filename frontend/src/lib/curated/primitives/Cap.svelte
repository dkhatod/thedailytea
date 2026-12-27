<script lang="ts">
	import { highlightLineRuns, initialIsMarked, type PrintedLineRange } from '../../reader/printedPassage';
	import type { ReaderPrimitive } from '../page-plan';

	interface Props {
		primitive: ReaderPrimitive;
		colour: string;
		highlight?: PrintedLineRange[] | null;
	}

	let { primitive, colour, highlight = null }: Props = $props();
	const runs = $derived(
		primitive.initial_text
			? highlightLineRuns(
					primitive.initial_text,
					highlight?.filter((range) => range.initial)
				)
			: []
	);
	const marked = $derived(initialIsMarked(primitive.initial_text, highlight));
</script>

<!-- why: a drop cap is its own box, never a floated glyph · docs/reader.md -->
<span
	class="curated-cap"
	aria-hidden={marked ? undefined : 'true'}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:font-size="{(primitive.initial_font_px ??
		(primitive.size_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
	style:line-height="{(primitive.initial_font_px ??
		(primitive.line_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
	style:height="{(primitive.initial_font_px ??
		(primitive.line_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
	style:color="var(--curated-accent, {colour})"
>{#each runs as run, i (i)}{#if run.marked}<mark class="printed-passage" tabindex="-1">{run.text}</mark>{:else}{run.text}{/if}{/each}</span
>
