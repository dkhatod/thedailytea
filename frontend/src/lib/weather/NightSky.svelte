<script lang="ts">
	import type { WeatherTheme } from './weather';
	import { slots, spread } from './effects';
	let { theme }: { theme: WeatherTheme } = $props();
	let scrollY = $state(0);
	const stars = slots(95);
</script>

<svelte:window bind:scrollY />

<div class="night-sky" data-weather={theme} style:--sky-scroll={`${scrollY}px`}>
	<div class="night-stars">
		{#each stars as index (index)}
			<i class="night-star" style:left="{spread(index, 367) * 100}%" style:top="{spread(index, 619) * 72}%" style:--star-size="{index % 7 === 0 ? 2.6 : index % 2 === 0 ? 1.8 : 1.1}px" style:opacity={.3 + spread(index, 277) * .65}></i>
		{/each}
	</div>
	<div class="night-glow"></div>
	<svg class="night-moon" viewBox="0 0 100 100" aria-hidden="true">
		<defs><mask id="backdrop-crescent"><rect width="100" height="100" fill="#fff"/><circle cx="66" cy="40" r="31" fill="#000"/></mask></defs>
		<circle cx="46" cy="52" r="34" fill="#f6e9c4" mask="url(#backdrop-crescent)"/>
	</svg>
	<div class="night-lamp">
		<svg viewBox="0 0 120 130" aria-hidden="true"><path d="M60 0V46" stroke="#0e0a07" stroke-width="3" fill="none"/><path d="M24 94Q34 46 60 40Q86 46 96 94Z" fill="#d89a4a" stroke="#0e0a07" stroke-width="2.5"/><ellipse cx="60" cy="97" rx="24" ry="6" fill="#fff0c0"/></svg>
	</div>
	<div class="night-vignette"></div>
</div>

<style>
	.night-sky { position: absolute; inset: 0; display: none; background: radial-gradient(ellipse at 86% -4%, #4a3220 0, transparent 52%), linear-gradient(#150f0b, #20150e 55%, #2b1d13); }
	:global(body[data-time='night']) .night-sky { display: block; }
	.night-stars { position: absolute; inset: 0; }
	.night-star { position: absolute; width: var(--star-size); height: var(--star-size); border-radius: 50%; background: #fff8e0; }
	.night-moon { position: absolute; top: 6rem; left: 7%; width: 70px; height: 70px; transform: translateY(calc(-1 * var(--sky-scroll))); filter: drop-shadow(0 0 22px rgba(255, 236, 180, .5)); }
	.night-glow { position: absolute; top: 4rem; left: calc(7% - 32px); width: 134px; height: 134px; transform: translateY(calc(-1 * var(--sky-scroll))); background: radial-gradient(circle, rgba(255, 236, 180, .08), transparent 70%); }
	.night-lamp { position: absolute; top: 0; right: 0; width: 72vw; height: 92vh; background: radial-gradient(ellipse at 94% 0%, rgba(255, 196, 110, .3), rgba(255, 196, 110, .1) 34%, transparent 66%); mix-blend-mode: screen; }
	.night-lamp svg { position: absolute; top: 0; right: 54px; width: 92px; height: auto; filter: drop-shadow(0 14px 26px rgba(255, 200, 110, .7)); }
	.night-vignette { position: absolute; inset: 0; background: radial-gradient(ellipse at 50% 38%, transparent 42%, rgba(0, 0, 0, .5) 100%); }
	[data-weather='cloudy'] .night-moon, [data-weather='rain'] .night-moon, [data-weather='thunder'] .night-moon, [data-weather='snow'] .night-moon, [data-weather='blizzard'] .night-moon, [data-weather='fog'] .night-moon,
	[data-weather='cloudy'] .night-glow, [data-weather='rain'] .night-glow, [data-weather='thunder'] .night-glow, [data-weather='snow'] .night-glow, [data-weather='blizzard'] .night-glow, [data-weather='fog'] .night-glow { opacity: .22; }
	[data-weather='cloudy'] .night-stars, [data-weather='rain'] .night-stars, [data-weather='thunder'] .night-stars, [data-weather='snow'] .night-stars, [data-weather='blizzard'] .night-stars, [data-weather='fog'] .night-stars { opacity: .25; }
	@media (min-width: 601px) and (max-width: 1399px) {
		.night-moon { top: 0; }
		.night-glow { top: -2rem; }
	}
	@media (max-width: 600px) {
		.night-moon { top: 12.8rem; right: 1.5rem; left: auto; width: 48px; height: 48px; }
		.night-glow { top: 11.5rem; right: 0; left: auto; width: 100px; height: 100px; }
	}
	@media (max-width: 1000px) { .night-lamp { background: radial-gradient(ellipse at 94% 0%, rgba(255, 196, 110, .22), transparent 60%); } .night-lamp svg { display: none; } }
</style>
