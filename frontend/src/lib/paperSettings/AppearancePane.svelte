<script lang="ts">
	   
                                                                         
                                                                 
                                                                     
                                                                  
                                           
    
	import { untrack } from 'svelte';

	import { PALETTES, type AppearanceMode, type Palette, type TextSize } from './device';

	let {
		paperName,
		ap,
		pal,
		text,
		hourNow,
		onAp,
		onPal,
		onText,
		bare = false
	}: {
		paperName: string;
		ap: AppearanceMode;
		pal: Palette;
		text: TextSize;
		hourNow: number;
		onAp: (v: AppearanceMode) => void;
		onPal: (v: Palette) => void;
		onText: (v: TextSize) => void;
		                                                                      
		bare?: boolean;
	} = $props();

	                                                                     
	                                                               
	                    
	const uid = untrack(
		() => paperName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'paper'
	);

	                                                                       
	const darkFor = (h: number): number =>
		h >= 7 && h < 17
			? 0
			: h >= 17 && h < 20
				? ((h - 17) / 3) * 100
				: h >= 20 || h < 5
					? 100
					: 100 - ((h - 5) / 2) * 100;
	const nowIs = $derived(darkFor(hourNow) >= 55 ? 'night' : 'day');

	const LIGHT = $derived<{ v: AppearanceMode; t: string; d: string }[]>([
		{ v: 'auto', t: 'Auto', d: `Follows the light where you are. Now: ${nowIs}.` },
		{ v: 'day', t: 'Day', d: 'Always bright.' },
		{ v: 'night', t: 'Night', d: 'Always dark, easy on the eyes.' }
	]);
	const LIGHT_VALUES: AppearanceMode[] = ['auto', 'day', 'night'];
	const SIZE_VALUES: TextSize[] = ['s', 'm', 'l', 'xl'];
	const SIZES: { v: TextSize; t: string; px: number }[] = [
		{ v: 's', t: 'Smaller', px: 15 },
		{ v: 'm', t: 'Default', px: 18 },
		{ v: 'l', t: 'Larger', px: 21 },
		{ v: 'xl', t: 'Largest', px: 25 }
	];
	const sizeWord = $derived(
		(SIZES.find((z) => z.v === text)?.t ?? 'Default').toLowerCase()
	);

	                                                                         
	                                                        
	const SWATCH: Record<Palette, readonly [string, string, string]> = {
		aizome: ['#f7f0e1', '#43576c', '#a03d14'],
		home: ['#fbf9f4', '#ece3cf', '#a4472d'],
		hojicha: ['#f7f0e1', '#87603c', '#9c3f18'],
		sencha: ['#f2f1e4', '#5d7252', '#38601f'],
		falcon: ['#f4f4ec', '#5a6a63', '#1f4c7c']
	};
	const palName = (p: Palette): string => p[0].toUpperCase() + p.slice(1);

	const today = new Date().toLocaleDateString('en-GB', {
		weekday: 'long',
		day: 'numeric',
		month: 'long'
	});

	                                                                    
                                                                   
                                                              
	function radioButtonKeys<T extends string>(
		e: KeyboardEvent,
		values: readonly T[],
		current: T,
		apply: (v: T) => void
	): void {
		if (!['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp'].includes(e.key)) return;
		e.preventDefault();
		const forward = e.key === 'ArrowRight' || e.key === 'ArrowDown';
		const i = values.indexOf(current);
		const n = values[(i + (forward ? 1 : values.length - 1)) % values.length];
		apply(n);
		(e.currentTarget as HTMLElement)
			.closest('[role="radiogroup"]')
			?.querySelector<HTMLElement>(`[data-val="${n}"]`)
			?.focus();
	}
</script>

{#snippet grad(id: string, c1: string, c2: string)}
	<linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
		<stop offset="0" stop-color={c1} />
		<stop offset="1" stop-color={c2} />
	</linearGradient>
{/snippet}

{#snippet dayArt(gradId: string)}
	<rect width="160" height="110" fill="#efe2c8" />
	<rect x="40" y="12" width="80" height="68" rx="4" fill="url(#{gradId})" />
	<circle cx="96" cy="34" r="9" fill="#ffe08a" />
	<circle cx="96" cy="34" r="15" fill="#ffe08a" opacity=".3" />
	<path d="M40 12h80v68H40zM80 12v68M40 46h80" fill="none" stroke="#3a2a1c" stroke-width="3" />
	<rect x="34" y="80" width="92" height="7" rx="2" fill="#c9b48a" />
	<path d="M22 110V86h22v24z" fill="#8a9c62" />
	<path d="M26 86q-2-14 6-20 2 10-2 20zM36 86q4-12 12-14-2 12-10 14z" fill="#6f8a55" />
	<rect x="132" y="70" width="3" height="38" fill="#3a2a1c" />
	<path d="M124 70l5-18h12l5 18z" fill="#d9c9a4" />
{/snippet}

{#snippet nightArt(gradId: string)}
	<rect width="160" height="110" fill="#1b2236" />
	<rect x="40" y="12" width="80" height="68" rx="4" fill="url(#{gradId})" />
	<circle cx="92" cy="32" r="9" fill="#f5efd8" />
	<circle cx="96" cy="30" r="8" fill="#26335a" />
	<circle cx="58" cy="26" r="1.4" fill="#fff" />
	<circle cx="72" cy="48" r="1.1" fill="#fff" />
	<circle cx="106" cy="56" r="1.3" fill="#fff" />
	<circle cx="62" cy="60" r="1" fill="#fff" />
	<path d="M40 12h80v68H40zM80 12v68M40 46h80" fill="none" stroke="#0b1022" stroke-width="3" />
	<rect x="34" y="80" width="92" height="7" rx="2" fill="#2f3a5c" />
	<path d="M22 110V86h22v24z" fill="#2b4a43" />
	<path d="M26 86q-2-14 6-20 2 10-2 20zM36 86q4-12 12-14-2 12-10 14z" fill="#3b6a5a" />
	<circle cx="133" cy="66" r="24" fill="#ffba68" opacity=".28" />
	<rect x="132" y="70" width="3" height="38" fill="#0b1022" />
	<path d="M124 70l5-18h12l5 18z" fill="#ffd38a" />
{/snippet}

<div class={bare ? 'ps-appear-bare' : 'formpane wide look'}>
	<div>
		<h2>How it looks on this device</h2>
		<p class="note">Only on this device. {paperName} and its printed editions don’t change.</p>
	</div>
	<div class="lookgrid">
		<div class="lookctl">
			<section aria-labelledby="lk1-{uid}">
				<h3 id="lk1-{uid}">Light</h3>
				<div class="windows" role="radiogroup" aria-label="Appearance">
					{#each LIGHT as { v, t, d } (v)}
						<button
							type="button"
							class="win"
							role="radio"
							aria-checked={ap === v}
							data-val={v}
							onclick={() => onAp(v)}
							onkeydown={(e) => radioButtonKeys(e, LIGHT_VALUES, ap, onAp)}
						>
							{#if v === 'day'}
								<svg viewBox="0 0 160 110" aria-hidden="true">
									<defs>{@render grad(`skd-${uid}-day`, '#bcd8e4', '#e6f0f0')}</defs>
									{@render dayArt(`skd-${uid}-day`)}
								</svg>
							{:else if v === 'night'}
								<svg viewBox="0 0 160 110" aria-hidden="true">
									<defs>{@render grad(`skn-${uid}-night`, '#1c2742', '#33426b')}</defs>
									{@render nightArt(`skn-${uid}-night`)}
								</svg>
							{:else}
								<svg viewBox="0 0 160 110" aria-hidden="true">
									<defs>
										{@render grad(`skd-${uid}-auto`, '#bcd8e4', '#e6f0f0')}
										{@render grad(`skn-${uid}-auto`, '#1c2742', '#33426b')}
										<clipPath id="half-{uid}-auto"
											><path d="M160 0v110H30L130 0z" /></clipPath
										>
									</defs>
									{@render dayArt(`skd-${uid}-auto`)}
									<g clip-path="url(#half-{uid}-auto)">{@render nightArt(`skn-${uid}-auto`)}</g>
								</svg>
							{/if}
							<span class="wt">{t}</span>
							<span class="wd">{d}</span>
						</button>
					{/each}
				</div>
			</section>
			<section aria-labelledby="lk2-{uid}">
				<h3 id="lk2-{uid}">Text size</h3>
				<div class="sizes" role="radiogroup" aria-label="Text size">
					{#each SIZES as { v, t, px } (v)}
						<button
							type="button"
							class="sz"
							role="radio"
							aria-checked={text === v}
							data-val={v}
							onclick={() => onText(v)}
							onkeydown={(e) => radioButtonKeys(e, SIZE_VALUES, text, onText)}
						>
							<span class="aa" style="font-size:{px}px">Aa</span>
							<span class="wt">{t}</span>
						</button>
					{/each}
				</div>
			</section>
			<section aria-labelledby="lk3-{uid}">
				<h3 id="lk3-{uid}">Palette</h3>
				<div class="ps-pals" role="radiogroup" aria-label="Palette">
					{#each PALETTES as p (p)}
						<button
							type="button"
							class="ps-pal"
							role="radio"
							aria-checked={pal === p}
							data-val={p}
							onclick={() => onPal(p)}
							onkeydown={(e) => radioButtonKeys(e, PALETTES, pal, onPal)}
						>
							<span class="ps-sw" aria-hidden="true">
								{#each SWATCH[p] as hex (hex)}
									<i style="background:{hex}"></i>
								{/each}
							</span>
							<span class="ps-pal-name">{palName(p)}</span>
						</button>
					{/each}
				</div>
			</section>
		</div>
		<article class="frontpage" aria-label="Preview of a printed page">
			<header>
				<span class="fp-date">{today}</span>
				<b class="fp-mast">{paperName}</b>
			</header>
			<h4>A house in Tokyo with no corridors</h4>
			<p class="deck">
				Every room opens onto the next. The architect says she drew the plan once and never
				moved a wall.
			</p>
			<div class="cols">
				<p>
					The house sits on a lot narrower than a bus. From the street it looks like a single
					grey door, and then the door opens and the light comes down through three floors of
					open stairs.
				</p>
				<p>
					There is no hallway to hide in. The kitchen leads to the study, the study to a
					reading room, and the reading room, by way of a small bridge, to the bedroom.
				</p>
			</div>
			<footer>You’re reading it at <b>{sizeWord}</b> size.</footer>
		</article>
	</div>
</div>

<style>
	.ps-pals {
		display: grid;
		grid-template-columns: repeat(5, minmax(0, 1fr));
		gap: calc(0.625 * var(--ps-rem, 16px));
	}
	.ps-pal {
		display: grid;
		justify-items: center;
		align-content: end;
		gap: calc(0.5 * var(--ps-rem, 16px));
		min-height: calc(5.75 * var(--ps-rem, 16px));
		padding: calc(0.75 * var(--ps-rem, 16px)) calc(0.25 * var(--ps-rem, 16px));
		border-radius: 14px;
		background: color-mix(in oklab, var(--sheet2, #eee1c8) 55%, var(--sheet, #fbf9f4));
		box-shadow: inset 0 0 0 1px var(--line, #d9cdb9);
		transition:
			translate 200ms cubic-bezier(0.23, 1, 0.32, 1),
			box-shadow 160ms ease,
			scale 120ms ease-out;
	}
	.ps-pal:hover {
		translate: 0 -2px;
	}
	.ps-pal:active {
		scale: 0.96;
	}
	.ps-pal[aria-checked='true'] {
		box-shadow:
			0 0 0 2.5px var(--cc, var(--brick, #a4472d)),
			0 14px 24px -16px color-mix(in oklab, var(--brick, #a4472d) 80%, #000);
	}
	.ps-sw {
		display: flex;
		gap: calc(0.375 * var(--ps-rem, 16px));
	}
	.ps-sw i {
		width: calc(1.125 * var(--ps-rem, 16px));
		height: calc(1.125 * var(--ps-rem, 16px));
		border-radius: 50%;
		box-shadow: inset 0 0 0 1px rgb(0 0 0 / 0.14);
	}
	.ps-pal-name {
		font: 500 calc(0.8125 * var(--ps-rem, 16px)) var(--sans, system-ui, sans-serif);
		color: var(--soft, #5c4a3d);
	}
	.ps-pal[aria-checked='true'] .ps-pal-name {
		color: var(--ink, #2a1a10);
		font-weight: 600;
	}
	@media (max-width: 720px) {
		.ps-pals {
			grid-template-columns: repeat(3, minmax(0, 1fr));
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.ps-pal {
			transition: none;
			animation: none;
		}
	}
</style>
