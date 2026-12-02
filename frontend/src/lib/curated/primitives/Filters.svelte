<script lang="ts">
	/**
	 * The page's tone treatments, once: one `<filter>` per distinct treatment the page states
	 * (ADR-0122 item 5). A primitive draws it with `filter: url(#id)` (`drawing.ts`).
	 *
	 * These are the press's own behaviours, not a CSS impression:
	 * - **duotone** maps luminance through two ink ramps — a two-plate separation, so the printed
	 *   colour is the art's own two tones and never a third one;
	 * - **one colour** is the same with one ink on the paper;
	 * - **screentone** tiles a dot at the stated pitch and angle, then keeps it only where the
	 *   image is dark: a halftone screen, stated in px so two editions print the same dots.
	 */
	import type { Filter } from '../page-plan';
	import { filterId } from '../drawing';

	interface Props {
		filters: Filter[];
	}

	let { filters }: Props = $props();

	const unique = $derived.by(() => {
		const seen = new Map<string, Filter>();
		for (const one of filters) seen.set(filterId(one), one);
		return [...seen.entries()];
	});

	function hex(value: string | null | undefined): string {
		return value && /^#[0-9a-f]{6}$/i.test(value) ? value : '#000000';
	}

	function channels(value: string): number[] {
		return [1, 3, 5].map((at) => parseInt(value.slice(at, at + 2), 16));
	}

	/** One channel's two-stop ramp: luminance 0 takes the dark ink, 1 the light one. */
	function rampAt(dark: string, light: string, at: number): string {
		const one = channels(dark)[at] / 255;
		const other = channels(light)[at] / 255;
		return `${one.toFixed(3)} ${other.toFixed(3)}`;
	}

	function dotTile(pitch: number, ink: string): string {
		const size = Math.max(2, Math.round(pitch));
		const dot = Math.max(1, Math.round(size * 0.5));
		const svg =
			`<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}">` +
			`<rect width="${size}" height="${size}" fill="#ffffff"/>` +
			`<circle cx="${size / 2}" cy="${size / 2}" r="${dot / 2}" fill="${ink}"/></svg>`;
		return `data:image/svg+xml;utf8,${encodeURIComponent(svg)}`;
	}

	/** The shipped grain's strength: a page that states no `alpha` prints the grain it always had. */
	const GRAIN_ALPHA = 0.18;

	/**
	 * The grain matrix: the turbulence's own luminance as a grey field, at the stated strength,
	 * blended `overlay` with the art. The field must VARY — a constant 0.5 grey is a veil, not a
	 * grain, and a veil is what this filter printed for two rounds (the hair's streaks were the
	 * photograph's own screen all along, FD1b).
	 */
	function grain(alpha: number | null | undefined): string {
		const strength = alpha ?? GRAIN_ALPHA;
		const luma = '0.33 0.33 0.33 0 0';
		return `${luma} ${luma} ${luma} 0 0 0 ${strength} 0`;
	}
</script>

<svg class="curated-filters" aria-hidden="true" width="0" height="0" focusable="false">
	<defs>
		{#each unique as [id, filter] (id)}
			<filter id={id} color-interpolation-filters="sRGB" x="0" y="0" width="1" height="1">
				{#if filter.kind === 'noise'}
					<!-- Film grain: isotropic fractal noise, fine and low, over the art's own colour.
					     The press opens the noise's own contrast first (the screen's curve, like the
					     screentone's 1.4): fractal noise clusters near mid-grey, and a grain that only
					     whispers is a veil. The row states its strength, never the curve. -->
					<feTurbulence
						type="fractalNoise"
						baseFrequency={(filter.pitch_px ?? 0.8) / 100}
						numOctaves="3"
						seed="7"
						result="grain"
					/>
					<feComponentTransfer in="grain" result="opened">
						<feFuncR type="linear" slope="3" intercept="-1" />
						<feFuncG type="linear" slope="3" intercept="-1" />
						<feFuncB type="linear" slope="3" intercept="-1" />
					</feComponentTransfer>
					<feColorMatrix
						in="opened"
						type="matrix"
						values={grain(filter.alpha)}
						result="soft-grain"
					/>
					<feBlend in="SourceGraphic" in2="soft-grain" mode="overlay" />
				{:else if filter.kind === 'screentone'}
					<feColorMatrix
						in="SourceGraphic"
						type="matrix"
						values="0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0 0 0 1 0"
						result="grey"
					/>
					<feComponentTransfer in="grey" result="ink">
						<feFuncR type="linear" slope="1.4" intercept="0" />
						<feFuncG type="linear" slope="1.4" intercept="0" />
						<feFuncB type="linear" slope="1.4" intercept="0" />
					</feComponentTransfer>
					<feImage
						href={dotTile(filter.pitch_px ?? 3, hex(filter.ink_hex))}
						result="dots"
						x="0"
						y="0"
						width={filter.pitch_px ?? 3}
						height={filter.pitch_px ?? 3}
					/>
					<feTile in="dots" result="screen" />
					<feComposite in="screen" in2="ink" operator="in" result="toned" />
					<feBlend in="SourceGraphic" in2="toned" mode="multiply" />
				{:else}
					<feColorMatrix
						in="SourceGraphic"
						type="matrix"
						values="0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0.33 0.33 0.33 0 0 0 0 0 1 0"
						result="grey"
					/>
					{#if filter.kind === 'duotone'}
						<feComponentTransfer in="grey" result="plate">
							<feFuncR type="table" tableValues={rampAt(hex(filter.dark_hex), hex(filter.light_hex), 0)} />
							<feFuncG type="table" tableValues={rampAt(hex(filter.dark_hex), hex(filter.light_hex), 1)} />
							<feFuncB type="table" tableValues={rampAt(hex(filter.dark_hex), hex(filter.light_hex), 2)} />
						</feComponentTransfer>
					{:else}
						<feComponentTransfer in="grey" result="plate">
							<feFuncR type="table" tableValues={rampAt(hex(filter.ink_hex), '#ffffff', 0)} />
							<feFuncG type="table" tableValues={rampAt(hex(filter.ink_hex), '#ffffff', 1)} />
							<feFuncB type="table" tableValues={rampAt(hex(filter.ink_hex), '#ffffff', 2)} />
						</feComponentTransfer>
					{/if}
				{/if}
			</filter>
		{/each}
	</defs>
</svg>
