<script lang="ts">
	import WeatherPanel from './WeatherPanel.svelte';
	import { formatTemperature, type TemperatureUnit, type Weather, type WeatherLocation } from './weather';
	import { homeWeather } from './context';

	const weather = homeWeather();
	const theme = $derived(weather?.theme ?? 'neutral');
	let temperatureUnit = $state<TemperatureUnit>('F');
	let observation = $state.raw<{ weather: Weather; place: WeatherLocation } | null>(null);
</script>

<details class="weather-settings" id="weather-settings">
	<summary class="wxchip" aria-label={observation ? `Local weather: ${formatTemperature(observation.weather.temperature, temperatureUnit)}, ${observation.weather.condition}, ${observation.place.label}. Change location` : 'Local weather: set location'}>
		<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true">
			{#if theme === 'clear'}
				<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5"/>
			{:else if theme === 'heat'}
				<path d="M12 3v11"/><circle cx="12" cy="17" r="3.5"/><path d="M16 6h3M16 9h2"/>
			{:else if theme === 'thunder'}
				<path d="M7 13a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 13z"/><path d="M12 13l-2 4h3l-2 4"/>
			{:else if theme === 'snow' || theme === 'blizzard'}
				<path d="M12 3v18M4.5 7.5l15 9M19.5 7.5l-15 9"/>{#if theme === 'blizzard'}<path d="M2 12h3M19 12h3"/>{/if}
			{:else if theme === 'fog'}
				<path d="M4 9h16M6 13h12M4 17h16"/>
			{:else if theme === 'wind'}
				<path d="M3 9h11a3 3 0 10-3-3M3 14h15a3 3 0 11-3 3"/>
			{:else if theme === 'rain'}
				<path d="M7 14a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 14z"/><path d="M8 17l-1 3M12 17l-1 3M16 17l-1 3"/>
			{:else}
				<path d="M7 18a4 4 0 010-8 5 5 0 019.5 1A3.5 3.5 0 0116.5 18z"/>
			{/if}
		</svg>
		<span>{observation ? `${formatTemperature(observation.weather.temperature, temperatureUnit)} · ${observation.weather.condition}` : 'Local weather · Set location'}</span>
	</summary>
	<div class="weather-popover"><WeatherPanel fetchweather={weather?.getWeather} onweather={(value) => { if (weather) weather.theme = value; }} onlocation={(value) => weather?.setSolarLocation?.(value)} onobservation={(value) => { observation = value; if (value) weather?.setSolar?.(value.weather.solar ?? null); }} onunit={(value) => temperatureUnit = value} /></div>
</details>

<style>
	.weather-settings { position: relative; margin-left: auto; pointer-events: auto; color: #5c4a3d; text-align: right; }
	.weather-settings .wxchip { display: flex; align-items: center; justify-content: center; gap: 7px; cursor: pointer; border: 0; padding: 5px 0; background: transparent; font: 600 10px system-ui, sans-serif; letter-spacing: .08em; text-transform: uppercase; list-style: none; }
	.weather-settings summary::-webkit-details-marker { display: none; }

	.weather-popover { position: absolute; top: calc(100% + 8px); right: 0; z-index: 20; width: min(21rem, calc(100vw - 32px)); text-align: left; letter-spacing: normal; text-transform: none; border-radius: 8px; box-shadow: 0 8px 24px #3f241714, 0 2px 6px #3f24170a; }

	.weather-settings:not([open]) > .weather-popover { display: none; }
	.weather-settings :global(:focus-visible) { outline: 2px solid #7f3925; outline-offset: 4px; }
	@media (max-width: 640px) { .weather-popover { right: 50%; transform: translateX(50%); } }
	@media (max-width: 640px), (pointer: coarse) { .weather-settings .wxchip { min-height: 44px; padding: 0 2px; } }
</style>
