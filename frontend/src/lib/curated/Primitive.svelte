<script lang="ts">
	/**
	 * One primitive of the page plan, drawn exactly as the plan states it
	 * (docs/curated-edition-implementation-plan.md §2.2, interface item 5): a
	 * text primitive stacks its lines at `y_px + i * line_px`, each box
	 * `line_px` tall, at `x_px`, never re-broken (`white-space: pre`), and
	 * against the edge the plan names (`align`: left, or right for a rundown's
	 * length and a group's count). The reader measures and decides nothing.
	 */
	import { headingLevel, ruleTone, textTone, type Palette, type Primitive } from './page-plan';
	import { pictureMode } from './picture-mode';
	import { pictureSrc } from './picture-src';

	interface Props {
		primitive: Primitive;
		palette: Palette;
		/** The first sheet a reader sees: its pictures load now, not when scrolled to. */
		eager?: boolean;
		interactive?: boolean;
	}

	let { primitive, palette, eager = false, interactive = false }: Props = $props();

	// The reader proxies; a station with no session states `raw` above the pages (picture-mode.ts).
	const pictures = pictureMode();

	// A picture draws its real image when the plan names one. The plan's box is law: the
	// picture covers it and is never allowed to resize it (object-fit), and the alt box is
	// what stands there when there is no url or the image fails to load.
	let broken = $state(false);
	$effect(() => {
		// A different url is a different image: give it its own chance to load.
		void primitive.src;
		broken = false;
	});
	const showImage = $derived(!!primitive.src && !broken);

	// The one control a reader has on a piece in the paper itself: "Not this one", shown on
	// hover or focus and, on a touch screen, after a long press (amendment 1 "Answers" Q1). It
	// bubbles a plain DOM event, so the reader that owns the record wires it once at the stage
	// and no third of the paper's five sheet mount points has to learn a new prop.
	const LONG_PRESS_MS = 500;
	let revealed = $state(false);
	let pressTimer: ReturnType<typeof setTimeout> | undefined;

	function pressStart(event: PointerEvent): void {
		// A mouse hovers instead; a finger holds.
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

	const level = $derived(headingLevel(primitive.role));
	const tag = $derived(level ? `h${level}` : 'p');
	const cut = $derived(primitive.cut ?? '');
	// A note number and a furniture label are the edition's accent (page kit §6); the rest of
	// the type is ink, and a part the style mutes is the muted ink. The plan states the tone.
	const colour = $derived(palette[textTone(primitive)]);
	const box = $derived({
		left: `${primitive.x_px}px`,
		top: `${primitive.y_px}px`,
		width: `${primitive.w_px}px`,
		height: `${primitive.h_px}px`
	});
</script>

{#if primitive.type === 'text'}
	<svelte:element
		this={tag}
		class="curated-text"
		class:curated-heading={level !== null}
		data-primitive="text"
		data-role={primitive.role}
		data-align={primitive.align ?? 'left'}
		data-item={primitive.item_id ?? undefined}
		data-cut={cut}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:color={colour}
		style:font-family="'curated-{cut}', var(--curated-fallback, sans-serif)"
		style:font-size="{primitive.size_px ?? 0}px"
		style:text-transform={primitive.caps ? 'uppercase' : undefined}
		style:letter-spacing={primitive.tracking_px ? `${primitive.tracking_px}px` : undefined}
		style:text-align={primitive.align ?? 'left'}
	>
		{#snippet lines()}
			{#each primitive.lines ?? [] as line, index (index)}
				<span
					class="curated-line"
					data-line={index}
					data-role={primitive.role}
					data-width={line.width_px}
					style:height="{primitive.line_px ?? 0}px"
					style:line-height="{primitive.line_px ?? 0}px"
				>{line.text}</span>
			{/each}
		{/snippet}
		{#if interactive && level !== null && primitive.item_id}
			<button type="button" class="article-control" data-article-control={primitive.item_id}>
				{@render lines()}
			</button>
			<button
				type="button"
				class="not-this-one"
				class:revealed
				data-not-this-one={primitive.item_id}
				onpointerdown={pressStart}
				onpointerup={pressEnd}
				onpointercancel={pressEnd}
				onpointerleave={pressEnd}
				onclick={notThisOne}
			>Not this one</button>
		{:else}
			{@render lines()}
		{/if}
	</svelte:element>
{:else if primitive.type === 'picture'}
	<div
		class="curated-picture"
		data-primitive="picture"
		data-role={primitive.role}
		data-src={primitive.src ? 'yes' : 'no'}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:border-color={palette.soft}
		style:color={palette.chalk}
	>
		{#if showImage}
			<img
				class="curated-image"
				src={pictureSrc(primitive, pictures) ?? ''}
				alt={primitive.alt ?? ''}
				loading={eager ? 'eager' : 'lazy'}
				decoding="async"
				onerror={() => (broken = true)}
			/>
		{:else if primitive.alt}
			<span class="curated-picture-label">{primitive.alt}</span>
		{/if}
		{#if primitive.play}
			<!-- A video's still says so: a play mark, and its length over the corner. -->
			<span class="curated-play" data-play aria-hidden="true"></span>
		{/if}
		{#if primitive.badge}
			<span class="curated-badge" data-badge>{primitive.badge}</span>
		{/if}
	</div>
{:else if primitive.type === 'line' || primitive.type === 'rule'}
	<div
		class="curated-rule"
		data-primitive={primitive.type}
		data-role={primitive.role}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:background={palette[ruleTone(primitive)]}
	></div>
{:else if primitive.type === 'marks'}
	<!-- A row of marks, one an episode of the series: those up to this one filled, the rest
	     open (page kit §5, "previously"). The counts come from the plan; this draws them. -->
	<div
		class="curated-marks"
		data-primitive="marks"
		data-role={primitive.role}
		data-filled={primitive.marks_filled}
		data-of={primitive.marks_of}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:color={palette.accent}
		aria-label={`${primitive.marks_filled} of ${primitive.marks_of}`}
	>
		{#each Array.from({ length: primitive.marks_of ?? 0 }, (_, index) => index + 1) as mark (mark)}
			<span
				class="curated-mark"
				class:curated-mark-filled={mark <= (primitive.marks_filled ?? 0)}
			></span>
		{/each}
	</div>
{:else if primitive.type === 'rows'}
	<!-- A list part: one whole line a row, each on its own baseline, in the block's type and
	     colour (§5). The composer did not break a row, so neither does the reader. -->
	<div
		class="curated-text curated-rows"
		data-primitive="rows"
		data-role={primitive.role}
		data-align={primitive.align ?? 'left'}
		data-item={primitive.item_id ?? undefined}
		data-cut={cut}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:color={colour}
		style:font-family="'curated-{cut}', var(--curated-fallback, sans-serif)"
		style:font-size="{primitive.size_px ?? 0}px"
		style:text-align={primitive.align ?? 'left'}
	>
		{#each primitive.lines ?? [] as line, index (index)}
			<span
				class="curated-line"
				data-row={index}
				style:height="{primitive.line_px ?? 0}px"
				style:line-height="{primitive.line_px ?? 0}px"
			>{line.text}</span
			>
		{/each}
	</div>
{:else}
	<div
		class="curated-placeholder"
		data-primitive={primitive.type}
		data-role={primitive.role}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:color={palette.soft}
	>{primitive.alt ?? ''}</div>
{/if}

<style>
	/* One page is print inside a fixed frame: no element here may inherit the
	   application's line-height, wrapping or smoothing (page kit §2). */
	.curated-text {
		position: absolute;
		margin: 0;
		padding: 0;
		/* Every cut is declared weight 400 normal and its file carries the weight
		   and slant (interface item 2), so no synthetic bold or italic is drawn. */
		font-weight: 400;
		font-style: normal;
		letter-spacing: 0;
		word-spacing: 0;
		white-space: pre;
		text-align: left;
		text-rendering: geometricPrecision;
		font-optical-sizing: none;
		font-variation-settings: normal;
		font-kerning: normal;
		font-variant-ligatures: none;
		font-variant-numeric: normal;
		hyphens: none;
		-webkit-font-smoothing: antialiased;
	}
	.article-control {
		all: unset;
		display: block;
		width: 100%;
		height: 100%;
		cursor: pointer;
	}
	.article-control:focus-visible { outline: 2px solid currentColor; outline-offset: 2px; }
	/* The quiet control: no box, no weight, and out of the way until the reader means it. */
	.not-this-one {
		position: absolute;
		right: 0;
		bottom: 100%;
		z-index: 3;
		padding: 2px 6px;
		border: 0;
		border-radius: 2px;
		background: transparent;
		color: inherit;
		font-family: system-ui, sans-serif;
		font-size: 9px;
		font-weight: 400;
		letter-spacing: 0;
		line-height: 1.4;
		white-space: nowrap;
		opacity: 0;
		pointer-events: none;
		cursor: pointer;
	}
	.curated-text:hover .not-this-one,
	.not-this-one.revealed,
	.not-this-one:focus-visible {
		opacity: 0.72;
		pointer-events: auto;
	}
	.not-this-one:hover { opacity: 1; }
	.curated-line {
		display: block;
		white-space: pre;
	}
	/* A row part is the same reset type as a text part: whole lines, one per row. */
	.curated-rows {
		overflow: hidden;
	}
	/* A heading element carries the lines; its type comes from the plan. */
	.curated-heading {
		font-weight: inherit;
		font-size: inherit;
	}
	.curated-picture {
		position: absolute;
		box-sizing: border-box;
		/* The plan's box is law: whatever the picture's own size, it draws inside this box
		   and is clipped to it, so it can never cover the words of the item under it. */
		overflow: hidden;
		border: 1px solid;
		display: flex;
		align-items: center;
		justify-content: center;
		font-family: 'curated-newsreader-400-opsz16';
		font-size: 10px;
		line-height: 12px;
	}
	/* The plan states the box; the picture covers it and never moves it (§5a). */
	.curated-image {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		object-fit: cover;
		display: block;
	}
	/* The play mark: a triangle in a soft disc, centred on the still. */
	.curated-play {
		position: absolute;
		top: 50%;
		left: 50%;
		width: 44px;
		height: 44px;
		margin: -22px 0 0 -22px;
		border-radius: 50%;
		background: color-mix(in srgb, var(--curated-ink, #000) 55%, transparent);
		box-shadow: 0 0 0 1px color-mix(in srgb, #fff 55%, transparent);
	}
	.curated-play::after {
		content: '';
		position: absolute;
		top: 50%;
		left: 50%;
		margin: -8px 0 0 -5px;
		border-style: solid;
		border-width: 8px 0 8px 13px;
		border-color: transparent transparent transparent #fff;
	}
	/* The length over the still: the paper's own words, in the corner. */
	.curated-badge {
		position: absolute;
		right: 6px;
		bottom: 6px;
		padding: 1px 6px;
		border-radius: 3px;
		background: color-mix(in srgb, #000 62%, transparent);
		color: #fff;
		font-family: 'curated-newsreader-400-opsz16';
		font-size: 11px;
		line-height: 16px;
	}
	.curated-picture-label {
		max-width: 90%;
		text-align: center;
		white-space: pre-wrap;
	}
	.curated-rule {
		position: absolute;
	}
	/* The series' marks: a row of small squares, filled up to this episode and open after
	   it, in the edition's accent (page kit §5, §6). */
	.curated-marks {
		position: absolute;
		box-sizing: border-box;
		display: flex;
		align-items: center;
		gap: 6px;
	}
	.curated-mark {
		width: 12px;
		height: 12px;
		box-sizing: border-box;
		border: 1px solid currentColor;
	}
	.curated-mark-filled {
		background: currentColor;
	}
	.curated-placeholder {
		position: absolute;
		box-sizing: border-box;
		font-family: 'curated-newsreader-400-opsz16';
		font-size: 10px;
		line-height: 12px;
		overflow: hidden;
	}
</style>
