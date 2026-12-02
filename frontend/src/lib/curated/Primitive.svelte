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
	// A refused numeral fill prints the ink the composer measured (the show's own colour,
	// or the page's paper); every other part prints its palette slot.
	const colour = $derived(primitive.form?.fill_ink ?? palette[textTone(primitive)]);
	// A picture-filled numeral is ONE background image clipped to the glyphs. A
	// repeating crop would put a tile seam inside the 09 (round 7's known defect);
	// `cover` + `no-repeat` and the stated focal share draw the stated picture.
	const marks = $derived(primitive.form);
	const glyphFill = $derived(marks?.fill_src && primitive.src ? marks : null);

	function alpha(hex: string | null | undefined, share: number): string {
		if (!hex || !/^#[0-9a-f]{6}$/i.test(hex)) return `rgba(6, 12, 30, ${share})`;
		const channels = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
		return `rgba(${channels.join(', ')}, ${share})`;
	}

	// The palette is a fact on the plan. A ground dissolves over the style's feather,
	// and its scrim covers only the side where this part's type stands.
	const night = $derived(marks?.night ?? palette.stock);
	const feather = $derived(Math.max(0, marks?.feather_px ?? 0));
	const featherAt = $derived(Math.max(0, 100 - Math.round((feather / Math.max(1, primitive.h_px)) * 100)));
	const featherMask = $derived(`linear-gradient(to bottom, #000 0%, #000 ${featherAt}%, transparent 100%)`);
	const scrimSide = $derived(marks?.scrim_side ?? 'left');
	const scrimWidth = $derived(
		Math.min(marks?.scrim_px ?? 0, scrimSide === 'bottom' ? primitive.h_px : primitive.w_px)
	);
	// The scrim holds its full strength over the shape's stated core, then fades: the
	// type stands on one solid ground, and the art past the core keeps its light.
	const scrimCore = $derived(Math.min(marks?.scrim_core_px ?? 0, scrimWidth));
	const scrimCorePct = $derived(
		scrimWidth > 0 ? Math.round((scrimCore / scrimWidth) * 100) : 0
	);
	// A bottom scrim is the koma panel's band: full width, solid to the type, fading up.
	// A bottom scrim is pinned to the foot of the box: `top: auto` is what keeps it there.
	// Without it the class's `top: 0` and the stated height win the over-constrained box and
	// the band prints at the head of the panel, veiling the art (RULING-L2.7 catch 3).
	const scrimStyle = $derived(
		scrimSide === 'bottom'
			? {
					top: 'auto',
					width: '100%',
					height: `${scrimWidth}px`,
					left: '0px',
					right: undefined,
					bottom: '0px',
					background: `linear-gradient(to top, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${scrimCorePct}%, ${alpha(night, 0)} 100%)`
				}
				: {
						top: undefined,
						width: `${scrimWidth}px`,
						height: undefined,
						left: scrimSide === 'right' ? undefined : '0px',
						right: scrimSide === 'right' ? '0px' : undefined,
						bottom: undefined,
						background:
							scrimSide === 'right'
								? `linear-gradient(to left, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${scrimCorePct}%, ${alpha(night, 0)} 100%)`
								: `linear-gradient(to right, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${scrimCorePct}%, ${alpha(night, 0)} 100%)`
				}
	);
	// A title uses the one crisp scrim below, never a soft radial smear.
	// A ground picture is architecture: its fit comes from the plan's scale fact, and
	// a scrim is drawn on the ground under the words, never as a second image.
	const ground = $derived(primitive.role === 'ground');
	const groundFit = $derived(primitive.picture_scale?.fit ?? 'cover');
	// The crop's focal: PICK-AND-CROP states where the subject sits, so the reader's cover
	// crop centres it instead of the file's middle (art-direction §5).
	const groundPosition = $derived.by(() => {
		const focal = marks?.focal ?? marks?.fill_focal ?? null;
		// A plate states where it hangs in its box: `top` keeps a whole picture under the
		// box's head (the koma panel), `fill` lets the focal place it (the hero's sky).
		const hang = primitive.anchor === 'top' ? '0%' : focal ? `${Math.round(focal[1] * 100)}%` : '50%';
		return `${focal ? Math.round(focal[0] * 100) : 50}% ${hang}`;
	});
	const groundSize = $derived(
		groundFit === 'width' ? '100% auto' : groundFit === 'height' ? 'auto 100%' : 'cover'
	);
	const scrim = $derived(primitive.picture_scale?.treatment === 'scrim');
	const pop = $derived(primitive.role === 'picture' && !!marks?.plane && !!marks?.bleed);
	const fillStyle = $derived.by(() => {
		if (!glyphFill || !primitive.src) return {};
		const [fx, fy] = glyphFill.fill_focal ?? [0.5, 0.5];
		const colour = glyphFill.fill_colour;
		// The cut numeral takes its hero's own colour as a soft multiply over the
		// sky: a warm film-title fill, not a second invented palette (method §10).
		const tint = primitive.role === 'numeral' && colour && /^#[0-9a-f]{6}$/i.test(colour)
			? `${colour}dd`
			: null;
		return {
			'background-image': tint
				? `linear-gradient(${tint}, ${tint}), url(${JSON.stringify(primitive.src)})`
				: `url(${JSON.stringify(primitive.src)})`,
			'background-blend-mode': tint ? 'multiply' : 'normal',
			// A numeral is one cut from the show's own sky: the banner keeps its
			// aspect and the glyphs take one unbroken crop, never a tile.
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
	// A numeral's edge is legibility, not a spectacle: the width is the fill's stated
	// fallback edge (style data), and the colour is the chord's ink over art or the
	// plane's own ink under fallback type. A row that states no edge draws none.
	// The stroke separates image from ground, so it is drawn on an art fill only: a
	// solid ink numeral with a hairline around it reads as a sticker (RULING A2).
	const strokePx = $derived(
		primitive.role === 'numeral' && glyphFill ? (marks?.fill_fallback?.edge_px ?? 0) : 0
	);
	const strokeColour = $derived(glyphFill ? (marks?.ink ?? palette.accent) : palette.ink);
	// A picture hardens only the edges its row earned; two plates that meet at a fold
	// state neither of the two, so the seam draws no second line (RULING-LAND item 5).
	const hardEdges = $derived(primitive.edges ?? ['top', 'left', 'right', 'bottom']);
	const borderWidth = $derived(
		['top', 'right', 'bottom', 'left']
			.map((edge) => (hardEdges.includes(edge as (typeof hardEdges)[number]) ? '1px' : '0px'))
			.join(' ')
	);
	// No picture means no invented field: the page's own ground shows through.
	const box = $derived({
		left: `${primitive.x_px}px`,
		top: `${primitive.y_px}px`,
		width: `${primitive.w_px}px`,
		height: `${primitive.h_px}px`
	});
</script>

{#if primitive.type === 'text'}
	<!-- A drop cap is its own box (NR1d): a sibling of the text block, not a glyph floated
	     inside it, so the plan's lines start at the block's own top and no cap ink touches them. -->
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
		<!-- A cut story's end mark rides its last line: one box of ink after the last word, never
		     a glyph, so no face is asked for a character it does not ship (owner, D138/D162).
		     Its size, shape and ink are the style's row, carried by the primitive. -->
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
		data-primitive="text"
		data-role={primitive.role}
		data-slot={primitive.slot ?? undefined}
		data-franchise={primitive.franchise_id ?? undefined}
		data-align={primitive.align ?? 'left'}
		data-item={primitive.item_id ?? undefined}
		data-cut={cut}
		data-fill-src={glyphFill?.fill_src ?? undefined}
		data-focal={glyphFill?.fill_focal ? glyphFill.fill_focal.join(',') : undefined}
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
		style:-webkit-text-fill-color={fillStyle['-webkit-text-fill-color']}
		style:color={fillStyle.color ?? colour}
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
					style:-webkit-text-stroke={strokePx > 0 ? `${strokePx}px ${strokeColour}` : undefined}
					style:background-image={fillStyle['background-image']}
					style:background-size={fillStyle['background-size']}
					style:background-repeat={fillStyle['background-repeat']}
					style:background-position={fillStyle['background-position']}
					style:background-blend-mode={fillStyle['background-blend-mode']}
					style:-webkit-background-clip={fillStyle['-webkit-background-clip']}
					style:background-clip={fillStyle['background-clip']}
					style:-webkit-text-fill-color={fillStyle['-webkit-text-fill-color']}
					style:color={fillStyle.color ?? colour}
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
		class:curated-picture--soft={!!marks?.plane || !!marks?.bleed}
		class:curated-picture--ground={ground}
		class:curated-picture--pop={pop}
		data-primitive="picture"
		data-role={primitive.role}
		data-slot={primitive.slot ?? undefined}
		data-franchise={primitive.franchise_id ?? undefined}
		data-src={primitive.src ? 'yes' : 'no'}
		data-plane={marks?.plane ?? undefined}
		data-credit={primitive.credit ?? undefined}
		data-hard-edge={borderWidth.includes('1px') ? hardEdges.join(' ') : undefined}
		style:left={box.left}
		style:top={box.top}
		style:width={box.width}
		style:height={box.height}
		style:border-width={borderWidth}
		style:border-color={ground ? 'transparent' : palette.soft}
		style:color={palette.chalk}
	>
		{#if ground}
			{#if showImage}
				<span
					class="curated-ground"
					style:background-image={`url(${JSON.stringify(pictureSrc(primitive, pictures) ?? '')})`}
					style:background-size={groundSize}
					style:background-position={groundPosition}
					style:-webkit-mask-image={featherMask}
					style:mask-image={featherMask}
				></span>
			{/if}
			{#if scrim}
				<span
					class="curated-scrim"
					style:top={scrimStyle.top}
					style:width={scrimStyle.width}
					style:height={scrimStyle.height}
					style:left={scrimStyle.left}
					style:right={scrimStyle.right}
					style:bottom={scrimStyle.bottom}
					style:background={scrimStyle.background}
				></span>
			{/if}
		{:else if showImage}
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
		{#if primitive.credit}
			<span
				class="curated-credit"
				data-credit-text
				style:color={primitive.src ? (marks?.ink ?? palette.paper) : undefined}
			>{primitive.credit}</span>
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
		isolation: isolate;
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
	/* A cut numeral's art fill is bounded by the plan's measured width share. */
	.curated-text[data-role='numeral'],
	.curated-line.curated-numeral-line {
		overflow: hidden;
	}
	/* A drop cap's own box (NR1d): the letter is a primitive-level span, not a floated
	   first glyph, so its ink box and the first lines' boxes never share a pixel. */
	.curated-end-mark {
		position: absolute;
		display: block;
	}

	.curated-end-mark-circle {
		border-radius: 50%;
	}

	.curated-end-mark-diamond {
		transform: rotate(45deg) scale(0.84);
	}

	.curated-cap {
		position: absolute;
		white-space: pre;
		pointer-events: none;
	}
	/* A drop cap is a type role: the composer broke the lines around its measured width. */
	/* A drop cap is a type role: the composer broke the lines around its measured width,
	   and its ink is the page's one accent (ADR-0113 2): the page states that token, so the
	   cap reads it and a page that lends no colour keeps the body's own ink. */
	.curated-line.curated-initial::first-letter {
		float: left;
		font-size: var(--curated-initial-size, 1em);
		line-height: 0.78;
		padding-right: 2px;
		color: var(--curated-accent, currentColor);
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
		font-family: var(--curated-face-body);
		font-size: 10px;
		line-height: 12px;
	}
	/* The plan states the box; the picture covers it and never moves it (§5a). */
	/* A plane picture dissolves at one edge; the crossing numeral is the page's
	   only hard edge (method §13). Masks need no image bytes or new primitive. */
	.curated-picture--soft {
		border-color: transparent;
		-webkit-mask-image: linear-gradient(to bottom, #000 0%, #000 82%, transparent 100%);
		mask-image: linear-gradient(to bottom, #000 0%, #000 82%, transparent 100%);
	}
	/* The sky is a ground, not a framed plate: the fit is the plan's scale fact. */
	.curated-picture--ground {
		border-color: transparent;
		overflow: visible;
	}
	/* A ground is the work itself: full source brightness, with a style-stated feather and
	   a local scrim on the type's side. No department name appears in the reader. */
	.curated-picture--ground { border-color: transparent; }
	/* The source is credited once, in the page's own footer, not on every frame. */
	.curated-picture--ground .curated-credit,
	.curated-picture--soft .curated-credit { display: none; }
	.curated-ground {
		position: absolute;
		inset: 0;
		background-position: center top;
		background-repeat: no-repeat;
	}
	.curated-scrim {
		position: absolute;
		top: 0;
		bottom: 0;
		pointer-events: none;
	}
	.curated-picture--pop {
		border-color: transparent;
		filter: drop-shadow(-9px 10px 14px rgba(2, 6, 20, 0.72));
	}
	/* A wall label stands on its own strip inside the cover, never on bare art. */
	.curated-text[data-role='title'][data-slot='index'] .curated-line {
		background: linear-gradient(90deg, rgba(6, 12, 30, .94), rgba(6, 12, 30, .72));
		box-shadow: 0 0 0 3px rgba(6, 12, 30, .86);
	}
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
		font-family: var(--curated-face-body);
		font-size: 11px;
		line-height: 16px;
	}
	/* The source's own credit, never an alt or an invented byline. */
	.curated-credit {
		position: absolute;
		left: 4px;
		top: 2px;
		max-width: 90%;
		padding: 0;
		overflow: hidden;
		white-space: nowrap;
		text-overflow: ellipsis;
		font-size: 9px;
		line-height: 11px;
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
		font-family: var(--curated-face-body);
		font-size: 10px;
		line-height: 12px;
		overflow: hidden;
	}
</style>
