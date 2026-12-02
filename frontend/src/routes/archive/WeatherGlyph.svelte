<script lang="ts">
	import { formatTemperature, weatherTheme, type TemperatureUnit } from '../../lib/weather/weather';
	import type { DailyWeather } from '../../lib/weather/provider';
	let { weather, unit }: { weather: DailyWeather | undefined; unit: TemperatureUnit } = $props();
	let theme = $derived(weather ? weatherTheme(weather.code, weather.maxCelsius) : 'neutral');
	const icons: Record<string, string> = { clear: '☀', heat: '☀', cloudy: '☁', rain: '☂', thunder: 'ϟ', snow: '❄', blizzard: '❄', fog: '≋', wind: '≋' };
	const labels: Record<string, string> = { clear: 'Clear', heat: 'Heat', cloudy: 'Cloudy', rain: 'Rain', thunder: 'Thunderstorm', snow: 'Snow', blizzard: 'Snow', fog: 'Fog', wind: 'Wind' };
</script>
{#if weather && theme !== 'neutral'}<span class="weather" role="img" aria-label={`${labels[theme]}, ${formatTemperature(weather.maxCelsius, unit)}`} title={`${labels[theme]}, ${formatTemperature(weather.maxCelsius, unit)}`}><span aria-hidden="true">{icons[theme]}</span> <span class="label" aria-hidden="true">{labels[theme]}, {formatTemperature(weather.maxCelsius, unit)}</span></span>{/if}
<style>.weather { display: inline-flex; gap: 4px; align-items: center; font: 12px system-ui, sans-serif; white-space: nowrap; }</style>
