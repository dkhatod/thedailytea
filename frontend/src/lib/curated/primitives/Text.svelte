<script lang="ts">
	import { headingLevel, textTone, type Palette, type ReaderPrimitive } from '../page-plan';
	import { highlightLineRuns, type PrintedLineRange } from '../../reader/printedPassage';
	import { drawingStyle, outlineStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
		interactive?: boolean;
		highlight?: PrintedLineRange[] | null;
	}

	let { primitive, palette, interactive = false, highlight = null }: Props = $props();
	function runs(text: string, index: number) {
		return highlightLineRuns(text, highlight?.filter((range) => range.lineIndex === index));
	}

	const level = $derived(headingLevel(primitive.role));
	const tag = $derived(level ? `h${level}` : 'p');
	const opens = $derived(primitive.open_item_id ?? (level !== null ? primitive.item_id : null));
	const pressed = $derived(interactive && (!!opens || !!primitive.page_ref));
	const cut = $derived(primitive.cut ?? '');
	const colour = $derived(primitive.form?.fill_ink ?? palette[textTone(primitive)]);
	const drawn = $derived(drawingStyle(primitive));
	const outlined = $derived(
		outlineStyle(primitive, palette[primitive.stroke_tone ?? 'ink'] ?? palette.ink)
	);
	const marks = $derived(primitive.form);
	const glyphFill = $derived(marks?.fill_src && primitive.src ? marks : null);
	const box = $derived({
		left: `${primitive.x_px}px`,
		top: `${primitive.y_px}px`,
		width: `${primitive.w_px}px`,
		height: `${primitive.h_px}px`
	});
	const fillStyle = $derived.by(() => {
		if (!glyphFill || !primitive.src) return {};
		const [fx, fy] = glyphFill.fill_focal ?? [0.5, 0.5];
		const colour = glyphFill.fill_colour;
		const tint = primitive.role === 'numeral' && colour && /^#[0-9a-f]{6}$/i.test(colour)
			? `${colour}dd`
			: null;
		return {
			'background-image': tint
				? `linear-gradient(${tint}, ${tint}), url(${JSON.stringify(primitive.src)})`
				: `url(${JSON.stringify(primitive.src)})`,
			'background-blend-mode': tint ? 'multiply' : 'normal',
			'background-size': primitive.role === 'numeral' ? 'auto 100%' : 'cover',
			'background-repeat': 'no-repeat',
			'background-position': `${Math.round(fx * 100)}% ${Math.round(fy * 100)}%`,
			'-webkit-background-clip': 'text',
			'background-clip': 'text',
			'-webkit-text-fill-color': 'transparent',
			color: 'transparent'
		};
	});
	const elementBackground = $derived(glyphFill ? fillStyle['background-image'] : null);
	const strokePx = $derived(
		primitive.role === 'numeral' && glyphFill ? (marks?.fill_fallback?.edge_px ?? 0) : 0
	);
	const strokeColour = $derived(glyphFill ? (marks?.ink ?? palette.accent) : palette.ink);

	const LONG_PRESS_MS = 500;
	let revealed = $state(false);
	let pressTimer: ReturnType<typeof setTimeout> | undefined;

	function pressStart(event: PointerEvent): void {
		if (event.pointerType === 'mouse' || !interactive || !primitive.item_id) return;
		event.stopPropagation();
		pressTimer = setTimeout(() => (revealed = true), LONG_PRESS_MS);
	}

	function pressEnd(): void {
		clearTimeout(pressTimer);
	}

	function notThisOne(event: MouseEvent): void {
		event.stopPropagation();
		event.preventDefault();
		(event.currentTarget as HTMLElement).dispatchEvent(
			new CustomEvent('notthisone', {
				detail: { itemId: primitive.item_id },
				bubbles: true
			})
		);
		revealed = false;
	}
</script>

<!-- A drop cap is its own box (NR1d): a sibling of the text block, never a floated glyph. -->
{#if primitive.initial_text && primitive.initial_lines}
	<span
		class="curated-cap"
		aria-hidden="true"
		style:left={box.left}
		style:top={box.top}
		style:font-size="{(primitive.initial_font_px ??
			(primitive.size_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
		style:line-height="{(primitive.initial_font_px ??
			(primitive.line_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
		style:height="{(primitive.initial_font_px ??
			(primitive.line_px ?? 0) * (primitive.initial_lines ?? 1)).toFixed(2)}px"
		style:color="var(--curated-accent, {colour})"
	>{primitive.initial_text}</span
	>
{/if}
{#if primitive.end_mark}
	<!-- A cut story's end mark rides its last line: one box of ink, never a glyph. -->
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

<svelte:element
	this={tag}
	class="curated-text"
	class:curated-heading={level !== null}
	class:curated-title-scrim={primitive.role === 'title' && marks?.plane === 'type'}
	class:curated-outline={primitive.stroke_only}
	data-primitive="text"
	data-role={primitive.role}
	data-group={primitive.group_id ?? undefined}
	data-slot={primitive.slot ?? undefined}
	data-franchise={primitive.franchise_id ?? undefined}
	data-align={primitive.align ?? 'left'}
	data-item={primitive.item_id ?? undefined}
	data-cut={cut}
	data-fill-src={glyphFill?.fill_src ?? undefined}
	data-focal={glyphFill?.fill_focal ? glyphFill.fill_focal.join(',') : undefined}
	data-writing-mode={primitive.writing_mode === 'vertical' ? 'vertical' : undefined}
	style={drawn}
	style:left={box.left}
	style:top={box.top}
	style:width={box.width}
	style:height={box.height}
	style:background-image={elementBackground}
	style:background-size={fillStyle['background-size']}
	style:background-repeat={fillStyle['background-repeat']}
	style:background-position={fillStyle['background-position']}
	style:background-blend-mode={fillStyle['background-blend-mode']}
	style:-webkit-background-clip={fillStyle['-webkit-background-clip']}
	style:background-clip={fillStyle['background-clip']}
	style:-webkit-text-fill-color={primitive.stroke_only
		? 'transparent'
		: fillStyle['-webkit-text-fill-color']}
	style:-webkit-text-stroke={outlined['-webkit-text-stroke']}
	style:color={primitive.stroke_only ? 'transparent' : (fillStyle.color ?? colour)}
	style:font-family="'curated-{cut}', var(--curated-fallback, sans-serif)"
	style:font-size="{primitive.size_px ?? 0}px"
	style:text-transform={primitive.caps ? 'uppercase' : undefined}
	style:letter-spacing={primitive.tracking_px ? `${primitive.tracking_px}px` : undefined}
	style:--curated-initial-size={primitive.initial_lines
		? `${(primitive.size_px ?? 0) * primitive.initial_lines}px`
		: undefined}
	style:text-align={primitive.align ?? 'left'}
>
	{#snippet lines()}
		<!-- No whitespace before this block: the text is pre-set, so a template newline
		     would push the first line down one line (the cap sibling replaced it). -->
		{#each primitive.lines ?? [] as line, index (index)}
			<span
				class="curated-line"
				class:curated-cut-edge={!!glyphFill && !!marks?.cross}
				class:curated-initial={index === 0 &&
					!!primitive.initial_lines &&
					!primitive.initial_text}
				class:curated-numeral-line={primitive.role === 'numeral'}
				data-hard-edge={strokePx > 0 ? 'true' : undefined}
				data-line={index}
				data-role={primitive.role}
				data-width={line.width_px}
				style:margin-left={line.indent_px ? `${line.indent_px}px` : undefined}
				style:-webkit-text-stroke={primitive.stroke_only
					? outlined['-webkit-text-stroke']
					: strokePx > 0
						? `${strokePx}px ${strokeColour}`
						: undefined}
				style:background-image={fillStyle['background-image']}
				style:background-size={fillStyle['background-size']}
				style:background-repeat={fillStyle['background-repeat']}
				style:background-position={fillStyle['background-position']}
				style:background-blend-mode={fillStyle['background-blend-mode']}
				style:-webkit-background-clip={fillStyle['-webkit-background-clip']}
				style:background-clip={fillStyle['background-clip']}
				style:-webkit-text-fill-color={primitive.stroke_only
					? 'transparent'
					: fillStyle['-webkit-text-fill-color']}
				style:color={primitive.stroke_only ? 'transparent' : (fillStyle.color ?? colour)}
				style:height="{primitive.line_px ?? 0}px"
				style:line-height="{primitive.line_px ?? 0}px"
			>{#each runs(line.text, index) as run, i (i)}{#if run.marked}<mark class="printed-passage" tabindex="-1">{run.text}</mark>{:else}{run.text}{/if}{/each}</span>
		{/each}
	{/snippet}
	{#if pressed}
		<button
			type="button"
			class="article-control"
			data-article-control={opens ?? undefined}
			data-page-ref={primitive.page_ref ?? undefined}
		>
			{@render lines()}
		</button>
		{#if opens}
			<button
				type="button"
				class="not-this-one"
				class:revealed
				data-not-this-one={opens}
				onpointerdown={pressStart}
				onpointerup={pressEnd}
				onpointercancel={pressEnd}
				onpointerleave={pressEnd}
				onclick={notThisOne}
			>Not this one</button>
		{/if}
	{:else}
		{@render lines()}
	{/if}
</svelte:element>
