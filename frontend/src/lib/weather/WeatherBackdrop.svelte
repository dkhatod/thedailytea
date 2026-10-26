<script lang="ts">
	import type { WeatherTheme } from './weather';
	let { theme = 'neutral' }: { theme?: WeatherTheme } = $props();
	let paused = $state(false);
	const slots = (count: number) => Array.from({ length: count }, (_, index) => index);
	const spread = (index: number, seed: number) => ((index + 1) * seed % 997) / 997;
	const cloudCounts: Partial<Record<WeatherTheme, number>> = { cloudy: 5, rain: 5, thunder: 6, wind: 3 };
	const particleCounts: Partial<Record<WeatherTheme, number>> = { rain: 80, thunder: 140, snow: 60, blizzard: 170 };
	let cloudSlots = $derived(slots(cloudCounts[theme] ?? 0));
	let particleSlots = $derived(slots(particleCounts[theme] ?? 0));
	const windSlots = slots(26);
	const leafSlots = slots(12);
	const fogSlots = slots(3);
	const leafColors = ['#a4472d', '#c9873a', '#7a6a2c'];
	const cloudyThemes: WeatherTheme[] = ['cloudy', 'rain', 'thunder', 'wind'];
	const wetThemes: WeatherTheme[] = ['rain', 'thunder'];
	const snowyThemes: WeatherTheme[] = ['snow', 'blizzard'];
	let animated = $derived(['cloudy', 'rain', 'thunder', 'snow', 'blizzard', 'fog', 'wind'].includes(theme));
</script>

<div class="backdrop" data-weather={theme} data-paused={paused} aria-hidden="true">
	<div class="wash"></div>
	{#if cloudyThemes.includes(theme)}
		{#each cloudSlots as index (index)}
			<div class="cloud" style:top="{2 + index * 9}%" style:width="{320 + index * 40}px" style:--duration="{55 + index * 14}s" style:--delay="{-index * 13}s"></div>
		{/each}
	{/if}
	{#if wetThemes.includes(theme) || snowyThemes.includes(theme)}
		{#each particleSlots as index (index)}
			<i class="particle" style:left="{spread(index, 367) * (theme === 'blizzard' ? 140 : 100)}%" style:--size="{(theme === 'blizzard' ? 2 : 3) + spread(index, 227) * 4}px" style:--duration="{wetThemes.includes(theme) ? .55 + spread(index, 433) * .45 : theme === 'blizzard' ? 1.4 + spread(index, 433) * 1.6 : 7 + spread(index, 433) * 6}s" style:--delay="{-spread(index, 619) * (wetThemes.includes(theme) ? 1.2 : 12)}s" style:--opacity={wetThemes.includes(theme) ? .25 + spread(index, 277) * .35 : .9} style:--height="{26 + spread(index, 491) * 30}px"></i>
		{/each}
	{/if}
	{#if theme === 'thunder'}
		<div class="lightning-glow"></div>
		<svg class="lightning" viewBox="0 0 100 180" fill="none" aria-hidden="true"><path d="M62 0 25 78h29L19 180l65-117H56L82 0Z" fill="#fff9d6"/></svg>
	{/if}
	{#if snowyThemes.includes(theme)}<div class="ground-snow"></div>{/if}
	{#if theme === 'fog'}
		{#each fogSlots as index (index)}
			<div class="fogband" style:top="{14 + index * 26}%" style:animation-delay="{-index * 6}s"></div>
		{/each}
	{/if}
	{#if theme === 'wind'}
		{#each windSlots as index (index)}
			<i class="streak particle" style:top="{spread(index, 367) * 100}%" style:width="{90 + spread(index, 491) * 160}px" style:--duration="{.9 + spread(index, 433) * 1.2}s" style:--delay="{-spread(index, 619) * 2}s"></i>
		{/each}
		{#each leafSlots as index (index)}
			<i class="leaf" style:top="{10 + spread(index, 367) * 80}%" style:background={leafColors[index % 3]} style:--duration="{3 + spread(index, 433) * 3}s" style:--delay="{-spread(index, 619) * 6}s" style:--dy="{spread(index, 491) * 120 - 60}px"></i>
		{/each}
	{/if}
</div>

{#if animated}
	<button class="motion-control" type="button" onclick={() => { paused = !paused; }}>
		{paused ? 'Resume weather animation' : 'Pause weather animation'}
	</button>
{/if}

<style>
	/* Viewport geometry, palette and weather motifs follow the supplied homepage mockup. */
	.backdrop { position: fixed; inset: 0; z-index: 0; overflow: hidden; pointer-events: none; user-select: none; }
	.wash { position: absolute; inset: 0; }
	[data-weather='clear'] .wash { background: radial-gradient(circle at 88% -5%, #ffd6788c, #ffd67800 45%); }
	[data-weather='heat'] .wash { background: radial-gradient(circle at 90% -8%, #ffaa3cb3, #ffaa3c00 50%), linear-gradient(#ffbe5a2e, transparent 40%); }
	[data-weather='cloudy'] .wash { background: linear-gradient(#a9adb32b, transparent 65%); }
	[data-weather='rain'] .wash { background: linear-gradient(#7d8b9859, #7d8b9800 55%); }
	[data-weather='thunder'] .wash { background: linear-gradient(#4b556380, transparent 60%); }
	[data-weather='snow'] .wash { background: linear-gradient(#dfe8f1, #dfe8f100 50%); }
	[data-weather='blizzard'] .wash { background: linear-gradient(#cfd9e3, #cfd9e300 65%); }
	[data-weather='fog'] .wash { background: linear-gradient(#ebebe6d9, #ebebe64d 70%); }
	[data-weather='wind'] .wash { background: linear-gradient(#d6e0e64d, transparent 60%); }
	.cloud { position: absolute; left: -30%; width: 420px; height: 120px; border-radius: 60px; filter: blur(38px); background: #8794a0; opacity: .35; animation: weather-drift var(--duration) linear infinite; animation-delay: var(--delay); }
	[data-weather='rain'] .cloud { opacity: .4; }
	[data-weather='thunder'] .cloud { background: #4f5966; opacity: .5; }
	[data-weather='wind'] .cloud { opacity: .22; }
	.particle { position: absolute; top: -8%; width: 1.5px; height: var(--height, 42px); background: linear-gradient(transparent, #5f7183); opacity: var(--opacity, .5); animation: weather-fall var(--duration) linear infinite; animation-delay: var(--delay); }
	[data-weather='snow'] .particle, [data-weather='blizzard'] .particle { top: -4%; width: var(--size); height: var(--size); border-radius: 50%; background: #fff; box-shadow: 0 0 4px #b9c4cf; opacity: .9; animation-name: weather-snow; }
	[data-weather='blizzard'] .particle { animation-name: weather-blow; }
	.ground-snow { position: absolute; inset-inline: 0; bottom: 0; height: 70px; background: radial-gradient(ellipse at 15% 100%, #fff 0 58%, transparent 60%), radial-gradient(ellipse at 50% 100%, #fff 0 52%, transparent 54%), radial-gradient(ellipse at 84% 100%, #fff 0 60%, transparent 62%); filter: drop-shadow(0 -2px 3px #788ca040); }
	[data-weather='blizzard'] .ground-snow { height: 120px; }
	.fogband { position: absolute; left: -20%; top: 20%; width: 140%; height: 230px; background: #f0f0ebbf; filter: blur(42px); animation: weather-fog 18s ease-in-out infinite alternate; }

	[data-weather='wind'] .streak { left: -20%; width: 170px; height: 2px; background: linear-gradient(90deg, transparent, #5a504661, transparent); animation-name: weather-gust; }
	.leaf { position: absolute; left: -5%; width: 14px; height: 8px; border-radius: 70% 0; background: #a9825a; opacity: .65; animation: weather-leaf var(--duration) linear infinite; animation-delay: var(--delay); }
	/* A gradual glow replaces the mockup's rapid full-screen lightning flashes. */
	.lightning-glow { position: absolute; inset: 0; background: radial-gradient(ellipse at 82% 4%, #fff9d6a6, transparent 50%); opacity: 0; animation: weather-lightning-glow 9s ease-in-out infinite; }
	.lightning { position: absolute; right: 10%; top: 0; width: 90px; height: 180px; opacity: 0; animation: weather-lightning 9s ease-in-out infinite; }
	[data-paused='true'] .cloud, [data-paused='true'] .particle, [data-paused='true'] .fogband, [data-paused='true'] .leaf, [data-paused='true'] .lightning, [data-paused='true'] .lightning-glow { animation-play-state: paused; }
	.motion-control { position: fixed; right: 14px; bottom: max(12px, env(safe-area-inset-bottom)); z-index: 10; padding: 6px 9px; border: 1px solid #d9cdb9; border-radius: 4px; color: #5c4a3d; background: #fbf9f4e6; font: 10px/1.5 system-ui, sans-serif; cursor: pointer; }
	.motion-control:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
	@keyframes weather-lightning-glow { 0%, 55%, 100% { opacity: 0; } 76% { opacity: .24; } }
	@keyframes weather-lightning { 0%, 55%, 100% { opacity: 0; } 76% { opacity: .32; } }
	@keyframes weather-drift { to { transform: translateX(160vw); } }
	@keyframes weather-fall { to { transform: translateY(115vh); } }
	@keyframes weather-snow { 0% { transform: translate(0, 0); } 50% { transform: translate(18px, 55vh); } 100% { transform: translate(-8px, 112vh); } }
	@keyframes weather-blow { from { transform: translate(0, 0); } to { transform: translate(-45vw, 110vh); } }
	@keyframes weather-fog { to { transform: translateX(10%); } }
	@keyframes weather-gust { to { transform: translateX(140vw); } }
	@keyframes weather-leaf { to { transform: translate(130vw, var(--dy)) rotate(900deg); } }
	@media (prefers-reduced-motion: reduce) { .cloud, .particle, .fogband, .leaf, .lightning, .lightning-glow { animation: none; } .particle, .leaf, .motion-control, .lightning, .lightning-glow { display: none; } .cloud { left: 8%; } }
</style>
