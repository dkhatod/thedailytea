<script lang="ts">
	import type { Palette, ReaderPrimitive } from '../page-plan';
	import { pictureMode } from '../picture-mode';
	import { maskSrc, pictureSrc } from '../picture-src';
	import { watchImage, watchMask } from '../picture-watch';
	import { drawingStyle } from '../drawing';

	interface Props {
		primitive: ReaderPrimitive;
		palette: Palette;
		eager?: boolean;
	}

	let { primitive, palette, eager = false }: Props = $props();
	const pictures = pictureMode();
	let broken = $state(false);
	let maskFailed = $state(false);
	const drawn = $derived(drawingStyle(primitive, pictures, { maskUnavailable: maskFailed }));
	const showImage = $derived(!!primitive.src && !broken);
	const missing = $derived(!showImage);
	const missingWords = $derived(primitive.alt ?? primitive.credit ?? '');

	const marks = $derived(primitive.form);
	const mask = $derived(maskSrc(primitive, pictures));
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

	const night = $derived(marks?.night ?? palette.stock);
	const feather = $derived(Math.max(0, marks?.feather_px ?? 0));
	const featherAt = $derived(
		Math.max(0, 100 - Math.round((feather / Math.max(1, primitive.h_px)) * 100))
	);
	const featherMask = $derived(
		`linear-gradient(to bottom, #000 0%, #000 ${featherAt}%, transparent 100%)`
	);
	const scrimSide = $derived(marks?.scrim_side ?? 'left');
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
	data-placeholder={primitive.picture_placeholder ? 'true' : undefined}
	data-mask-missing={maskFailed ? (primitive.clip?.cutout_src ? 'cutout' : 'mask') : undefined}
	use:watchImage={{ src: primitive.src, set: (value) => (broken = value) }}
	use:watchMask={{ src: mask, set: (value) => (maskFailed = value) }}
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
		/>
	{:else if primitive.alt}
		<span class="curated-picture-label">{primitive.alt}</span>
	{/if}
	{#if missing}
			<span class="curated-missing" data-missing-words>{missingWords || 'no picture'}</span>
	{/if}
	{#if primitive.play}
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
