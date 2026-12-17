<script lang="ts">
	/**
	 * One picture primitive, drawn exactly as the plan states it (plan §2.2, §5a).
	 *
	 * The plan's box is law: the picture covers it and never resizes it, and the alt box is what
	 * stands there when there is no url or the image fails. A **ground** is architecture: its fit
	 * comes from the plan's scale fact, its feather and its local scrim from the form's marks, and
	 * it carries no frame. A labelled plate says who took it, once.
	 */
	import type { Palette, Primitive } from '../page-plan';
	import { pictureMode } from '../picture-mode';
	import { pictureSrc } from '../picture-src';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: Primitive;
		palette: Palette;
		eager?: boolean;
	}

	let { primitive, palette, eager = false }: Props = $props();
	const pictures = pictureMode();
	const drawn = $derived(drawingStyle(primitive, pictures));
	let broken = $state(false);
	$effect(() => {
		// A different url is a different image: give it its own chance to load.
		void primitive.src;
		broken = false;
	});
	const showImage = $derived(!!primitive.src && !broken);
	// G23b: a picture whose file does not arrive is a STATED state, never a lit empty frame.
	// The plate is the page's own quiet tone with the plan's own words (alt, else credit), and
	// the shooter counts it (`data-missing`), so a missing picture reads as one at a glance.
	const missing = $derived(!showImage);
	const missingWords = $derived(primitive.alt ?? primitive.credit ?? '');

	const marks = $derived(primitive.form);
	// A shot that prints off-centre: the plan's stated focal is the image's own centre.
	const focal = $derived(
		primitive.picture_focal
			? `${Math.round(primitive.picture_focal[0] * 100)}% ${Math.round(primitive.picture_focal[1] * 100)}%`
			: undefined
	);
	const ground = $derived(primitive.role === 'ground');
	const groundFit = $derived(primitive.picture_scale?.fit ?? 'cover');
	const groundPosition = $derived.by(() => {
		const focal = marks?.focal ?? marks?.fill_focal ?? null;
		const hang =
			primitive.anchor === 'top' ? '0%' : focal ? `${Math.round(focal[1] * 100)}%` : '50%';
		return `${focal ? Math.round(focal[0] * 100) : 50}% ${hang}`;
	});
	const groundSize = $derived(
		groundFit === 'width' ? '100% auto' : groundFit === 'height' ? 'auto 100%' : 'cover'
	);
	const scrim = $derived(primitive.picture_scale?.treatment === 'scrim');
	const pop = $derived(primitive.role === 'picture' && !!marks?.plane && !!marks?.bleed);

	function alpha(hex: string | null | undefined, share: number): string {
		if (!hex || !/^#[0-9a-f]{6}$/i.test(hex)) return `rgba(6, 12, 30, ${share})`;
		const channels = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
		return `rgba(${channels.join(', ')}, ${share})`;
	}

	// The palette is a fact on the plan. A ground dissolves over the style's feather, and its
	// scrim covers only the side where this part's type stands.
	const night = $derived(marks?.night ?? palette.stock);
	const feather = $derived(Math.max(0, marks?.feather_px ?? 0));
	const featherAt = $derived(
		Math.max(0, 100 - Math.round((feather / Math.max(1, primitive.h_px)) * 100))
	);
	const featherMask = $derived(
		`linear-gradient(to bottom, #000 0%, #000 ${featherAt}%, transparent 100%)`
	);
	const scrimSide = $derived(marks?.scrim_side ?? 'left');
	// A top burn or a bottom band runs down the box; a side scrim across it.
	const along_height = scrimSide === 'bottom' || scrimSide === 'top';
	const scrimWidth = $derived(
		Math.min(marks?.scrim_px ?? 0, along_height ? primitive.h_px : primitive.w_px)
	);
	const scrimCore = $derived(Math.min(marks?.scrim_core_px ?? 0, scrimWidth));
	const scrimCorePct = $derived(
		scrimWidth > 0 ? Math.round((scrimCore / scrimWidth) * 100) : 0
	);
	const scrimStyle = $derived(
		scrimSide === 'top'
			? {
					// The darkroom's burn: solid under the letters, fading down to the eye line.
					top: '0px',
					width: '100%',
					height: `${scrimWidth}px`,
					left: '0px',
					right: undefined,
					bottom: undefined,
					background: `linear-gradient(to bottom, ${alpha(night, 0.94)} 0%, ${alpha(night, 0.94)} ${scrimCorePct}%, ${alpha(night, 0)} 100%)`
				}
			: scrimSide === 'bottom'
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
	const hardEdges = $derived(primitive.edges ?? ['top', 'left', 'right', 'bottom']);
	const borderWidth = $derived(
		['top', 'right', 'bottom', 'left']
			.map((edge) => (hardEdges.includes(edge as (typeof hardEdges)[number]) ? '1px' : '0px'))
			.join(' ')
	);
</script>

<div
	class="curated-picture"
	class:curated-picture--soft={!!marks?.feather_px}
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
	data-missing={missing ? 'true' : undefined}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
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
			style:object-position={focal}
			src={pictureSrc(primitive, pictures) ?? ''}
			alt={primitive.alt ?? ''}
			loading={eager ? 'eager' : 'lazy'}
			fetchpriority={eager ? 'high' : undefined}
			decoding="async"
			onerror={() => (broken = true)}
		/>
	{:else if primitive.alt}
		<span class="curated-picture-label">{primitive.alt}</span>
	{/if}
	{#if missing}
		<!-- The stated absence: a quiet plate and the plan's words, never a bright box. -->
		<span class="curated-missing" data-missing-words>{missingWords || 'no picture'}</span>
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
