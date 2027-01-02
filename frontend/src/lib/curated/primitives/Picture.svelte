<script lang="ts">
	/**
	 * One picture primitive, drawn exactly as the plan states it (plan §2.2, §5a).
	 *
	 * The plan's box is law: the picture covers it and never resizes it, and the alt box is what
	 * stands there when there is no url or the image fails. A **ground** is architecture: its fit
	 * comes from the plan's scale fact, its feather and its local scrim from the form's marks, and
	 * it carries no frame. A labelled plate says who took it, once.
	 */
	import type { Palette, ReaderPrimitive } from '../page-plan';
	import { pictureMode } from '../picture-mode';
	import { maskSrc, pictureSrc, storedPictureSrc } from '../picture-src';
	import { watchImage, watchMask } from '../picture-watch';
	import { drawingStyle } from '../drawing';
	import { featherMaskOf, scrimStyleFor } from '../picture-scrim';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
		editionId?: string | null;
		eager?: boolean;
	}

	let { primitive, palette, editionId = null, eager = false }: Props = $props();
	const pictures = pictureMode();
	let broken = $state(false);
	let maskFailed = $state(false);
	const drawn = $derived(drawingStyle(primitive, pictures, { maskUnavailable: maskFailed }));
	const editionState = $derived(primitive.picture_rendition?.state ?? null);
	const editionBound = $derived(editionState === 'stored' || editionState === 'missing');
	const storedSource = $derived(storedPictureSrc(primitive, editionId, pictures));
	const rawSource = $derived(pictureSrc(primitive, pictures));
	const imageSrc = $derived(editionBound && pictures === 'proxy' ? storedSource : rawSource);
	const showImage = $derived(!!imageSrc && !broken);
	const storedMissing = $derived(editionBound && !showImage);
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
	const mask = $derived(maskSrc(primitive, pictures));
	const ground = $derived(primitive.role === 'ground');
	const whole = $derived(primitive.picture_scale?.fit === 'whole');
	// why: whole-fit crops a file whose aspect diverges from its content box (Shorts/letterbox); a bar-less whole fit keeps contain · owner captain-pr510
	// why: a bar-less whole fit box and file aspect already agree so contain draws the content frame · owner captain-pr510
	const wholeFit = $derived.by(() => {
		if (!whole) return undefined;
		const native = primitive.picture_scale?.native_px;
		if (!native || !native[0] || !native[1]) return 'contain';
		const fileAspect = native[0] / native[1];
		const boxAspect = primitive.h_px > 0 ? primitive.w_px / primitive.h_px : fileAspect;
		const divergence = Math.abs(fileAspect - boxAspect) / Math.max(fileAspect, boxAspect);
		return divergence > 0.02 ? 'cover' : 'contain';
	});
	const groundFit = $derived(primitive.picture_scale?.fit ?? 'cover');
	const groundPosition = $derived.by(() => {
		const focal = marks?.focal ?? marks?.fill_focal ?? null;
		const hang =
			primitive.anchor === 'top' ? '0%' : focal ? `${Math.round(focal[1] * 100)}%` : '50%';
		return `${focal ? Math.round(focal[0] * 100) : 50}% ${hang}`;
	});
	const groundSize = $derived(
		groundFit === 'width'
			? '100% auto'
			: groundFit === 'height'
			? 'auto 100%'
			: groundFit === 'whole'
			? 'contain'
			: 'cover'
	);
	const scrim = $derived(primitive.picture_scale?.treatment === 'scrim');
	const pop = $derived(primitive.role === 'picture' && !!marks?.plane && !!marks?.bleed);

	const featherMask = $derived(featherMaskOf(primitive, marks));
	const scrimStyle = $derived(scrimStyleFor(primitive, palette, marks));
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
	class:curated-picture--whole={whole}
	data-primitive="picture"
	data-role={primitive.role}
	data-slot={primitive.slot ?? undefined}
	data-franchise={primitive.franchise_id ?? undefined}
	data-src={primitive.src ? 'yes' : 'no'}
	data-fit={primitive.picture_scale?.fit ?? undefined}
	data-plane={marks?.plane ?? undefined}
	data-credit={primitive.credit ?? undefined}
	data-hard-edge={borderWidth.includes('1px') ? hardEdges.join(' ') : undefined}
	data-missing={missing ? 'true' : undefined}
	data-stored-missing={storedMissing ? 'true' : undefined}
	data-placeholder={primitive.picture_placeholder ? 'true' : undefined}
	data-mask-missing={maskFailed ? (primitive.clip?.cutout_src ? 'cutout' : 'mask') : undefined}
	use:watchImage={{ src: imageSrc, set: (value) => (broken = value) }}
	use:watchMask={{ src: mask, set: (value) => (maskFailed = value) }}
	style={drawn}
	style:left="{primitive.x_px}px"
	style:top="{primitive.y_px}px"
	style:width="{primitive.w_px}px"
	style:height="{primitive.h_px}px"
	style:background={whole ? (palette.mat ?? palette.paper) : undefined}
	style:border-width={borderWidth}
	style:border-color={ground ? 'transparent' : palette.soft}
	style:color={palette.chalk}
>
	{#if ground}
		{#if showImage}
			<span
				class="curated-ground"
				style:background-image={`url(${JSON.stringify(imageSrc ?? '')})`}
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
			style:object-fit={wholeFit}
			src={imageSrc ?? ''}
			alt={primitive.alt ?? ''}
			loading={eager ? 'eager' : 'lazy'}
			fetchpriority={eager ? 'high' : undefined}
			decoding="async"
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
