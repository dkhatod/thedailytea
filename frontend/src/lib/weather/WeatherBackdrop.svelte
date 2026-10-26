<script lang="ts">
	import type { WeatherTheme } from './weather';
	let { theme = 'neutral' }: { theme?: WeatherTheme } = $props();
	let paused = $state(false);
	let animated = $derived(['cloudy', 'rain', 'thunder', 'snow', 'blizzard', 'fog', 'wind'].includes(theme));
</script>

<div class="backdrop" data-weather={theme} data-paused={paused} aria-hidden="true">
	<div class="wash"></div>
	{#if ['cloudy', 'rain', 'thunder', 'fog', 'wind', 'blizzard'].includes(theme)}
		<div class="cloud"></div>
	{/if}
	{#if ['rain', 'thunder', 'snow', 'blizzard', 'wind'].includes(theme)}
		{#each [7, 21, 38, 56, 73, 91] as left (left)}
			<i class="particle" style:left="{left}%" style:--delay="{-left / 10}s"></i>
		{/each}
	{/if}
</div>

{#if animated}
	<button class="motion-control" type="button" onclick={() => { paused = !paused; }}>
		{paused ? 'Resume weather animation' : 'Pause weather animation'}
	</button>
{/if}

<style>
	.backdrop { position: absolute; inset: 0; overflow: hidden; pointer-events: none; user-select: none; }
	.wash { position: absolute; inset: 0; opacity: .45; }
	[data-weather='clear'] .wash { background: radial-gradient(ellipse at 90% 0, #ffd88770, transparent 60%); }
	[data-weather='heat'] .wash { background: radial-gradient(ellipse at 90% 0, #efa44580, transparent 70%); }
	[data-weather='cloudy'] .wash, [data-weather='wind'] .wash { background: linear-gradient(#a3adb830, transparent 70%); }
	[data-weather='rain'] .wash, [data-weather='thunder'] .wash { background: linear-gradient(#64788b50, transparent 80%); }
	[data-weather='snow'] .wash, [data-weather='blizzard'] .wash { background: linear-gradient(#c7deef65, transparent 80%); }
	[data-weather='fog'] .wash { background: linear-gradient(#d4d5ce70, #e4e5df30); }
	.cloud { position: absolute; top: 4%; left: -10%; width: 70%; height: 10rem; border-radius: 50%; background: radial-gradient(ellipse, #8493a322, transparent 70%); animation: drift 45s ease-in-out infinite alternate; }
	.particle { position: absolute; top: -10%; width: 1px; height: 24px; background: #64788b40; animation: fall 5s linear infinite; animation-delay: var(--delay); }
	[data-weather='snow'] .particle, [data-weather='blizzard'] .particle { width: 5px; height: 5px; border-radius: 50%; background: #e4edf5; animation-duration: 14s; }
	[data-weather='wind'] .particle { width: 40px; height: 1px; top: 30%; animation: breeze 12s ease-in-out infinite alternate; animation-delay: var(--delay); }
	[data-paused='true'] .cloud, [data-paused='true'] .particle { animation-play-state: paused; }
	.motion-control { position: relative; z-index: 1; margin: .5rem; padding: .4rem .65rem; border: 1px solid currentColor; border-radius: .25rem; color: inherit; background: var(--weather-panel-background, #fbf8ef); font: inherit; font-size: .8rem; cursor: pointer; }
	.motion-control:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
	@keyframes drift { to { transform: translateX(50%); } }
	@keyframes fall { to { transform: translate(20px, 110vh); } }
	@keyframes breeze { to { transform: translate(70px, 30px); } }
	@media (prefers-reduced-motion: reduce) { .cloud, .particle { animation: none; } .particle, .motion-control { display: none; } }
</style>
