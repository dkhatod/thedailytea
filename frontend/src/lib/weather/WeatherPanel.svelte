<script lang="ts" module>
	export type { WeatherTheme } from './weather';
</script>

<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { fetchWeather, searchCities } from './provider';
	import { loadLocation, saveLocation, type LocationStorage } from './storage';
	import { locationRecord, MAX_AGE_MS, type City, type Weather, type WeatherLocation, type WeatherTheme } from './weather';

	let { onweather }: { onweather?: (theme: WeatherTheme) => void } = $props();
	const inputId = $props.id();
	let place = $state<WeatherLocation | null>(null);
	let weather = $state<Weather | null>(null);
	let choosing = $state(true);
	let query = $state('');
	let cities = $state<City[]>([]);
	let busy = $state(false);
	let message = $state('');
	let storageMessage = $state('');
	let storage: LocationStorage | undefined;
	let controller: AbortController | undefined;
	let generation = 0;
	let expiry: ReturnType<typeof setTimeout> | undefined;
	let geoTimer: ReturnType<typeof setTimeout> | undefined;
	let mounted = false;
		let panel: HTMLElement | undefined = $state();
		let cityInput: HTMLInputElement | undefined = $state();
		let changeButton: HTMLButtonElement | undefined = $state();

		function preserveRemovedFocus() {
			if (!mounted) return;
			const active = document.activeElement;
			if (!active || !panel?.contains(active)) return;
			// Only repair focus lost by this update, never move focus from a surviving
			// control or from another part of the page during background work.
			void tick().then(() => {
				if (!mounted || active.isConnected || document.activeElement !== document.body) return;
				(choosing ? cityInput : changeButton)?.focus({ preventScroll: true });
			});
		}

	function cancel() {
		generation += 1;
		controller?.abort();
		clearTimeout(expiry);
		clearTimeout(geoTimer);
		busy = false;
		return generation;
	}
	function neutral() { weather = null; onweather?.('neutral'); }
	function persist(location: WeatherLocation | null) {
		storageMessage = storage && saveLocation(storage, location) ? '' : location
			? 'Browser storage is unavailable. This place will only be used for this visit.'
			: 'Browser storage is unavailable. The saved place could not be removed; clear site data before leaving a shared device.';
	}
	async function select(location: WeatherLocation, remember = true) {
		preserveRemovedFocus();
		const ticket = cancel();
		neutral();
		place = locationRecord(location.label, location.latitude, location.longitude);
		if (remember) persist(place);
		choosing = false;
		cities = [];
		message = '';
		busy = true;
		controller = new AbortController();
		try {
			const result = await fetchWeather(place, controller.signal);
			if (!mounted || ticket !== generation) return;
			preserveRemovedFocus();
			weather = result;
			onweather?.(result.theme);
			expiry = setTimeout(() => {
				if (ticket !== generation) return;
				neutral();
				message = 'This weather observation is no longer current. Retry for a fresh observation.';
			}, Math.max(1, result.observedAt + MAX_AGE_MS - Date.now() + 1));
		} catch {
			if (!mounted || ticket !== generation) return;
			neutral();
			message = 'Current weather is unavailable or out of date. Retry or choose another place.';
		} finally { if (mounted && ticket === generation) busy = false; }
	}
	function change() {
		preserveRemovedFocus();
		cancel(); neutral(); choosing = true; cities = []; message = '';
	}
	function clear() {
		preserveRemovedFocus();
		cancel(); neutral(); place = null; choosing = true; cities = []; query = ''; message = ''; persist(null);
	}
	function editQuery() {
		cancel(); cities = []; message = '';
	}
	async function search(event: SubmitEvent) {
		event.preventDefault();
		const ticket = cancel();
		cities = []; message = ''; busy = true;
		controller = new AbortController();
		try {
			const results = await searchCities(query, controller.signal);
			if (!mounted || ticket !== generation) return;
			cities = results;
			if (!results.length) message = 'No matching cities. Try a nearby city or another spelling.';
		} catch {
			if (mounted && ticket === generation) { neutral(); message = 'City search is unavailable. Check the city name and try again.'; }
		} finally { if (mounted && ticket === generation) busy = false; }
	}
	function locate() {
		const ticket = cancel(); neutral(); cities = []; message = '';
		if (!navigator.geolocation) { message = 'Geolocation is unavailable. Search for a city instead.'; return; }
		busy = true;
		const fail = () => {
			if (!mounted || ticket !== generation) return;
			cancel();
			message = 'Location was not available or permission was denied. Search for a city instead.';
		};
		geoTimer = setTimeout(fail, 12000);
		try {
			navigator.geolocation.getCurrentPosition(position => {
				if (!mounted || ticket !== generation) return;
				clearTimeout(geoTimer);
				try { void select(locationRecord('Your selected area', position.coords.latitude, position.coords.longitude)); }
				catch { fail(); }
			}, fail, { enableHighAccuracy: false, maximumAge: 0, timeout: 10000 });
		} catch { fail(); }
	}
	onMount(() => {
		mounted = true;
		onweather?.('neutral');
		try { storage = window.localStorage; } catch { /* Storage is optional. */ }
		const saved = storage ? loadLocation(storage) : null;
		if (saved) void select(saved, false);
		return () => { mounted = false; cancel(); onweather?.('neutral'); };
	});
</script>

<section bind:this={panel} class="weather-panel" aria-label="Local weather">
	<div aria-live="polite" aria-atomic="true">
		{#if weather && place}
			<p class="observation"><strong>{Math.round(weather.temperature)}°C</strong> · {weather.condition}</p>
			<p>{place.label} · Observed <time datetime={new Date(weather.observedAt).toISOString()}>{new Date(weather.observedAt).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}</time></p>
		{:else if busy}
			<p>Looking up {choosing ? 'your place' : 'weather'}…</p>
		{:else}
			<p>{place ? `Weather for ${place.label}` : 'A little weather with your paper?'}</p>
		{/if}
		{#if message}<p class="notice">{message}</p>{/if}
		{#if storageMessage}<p class="notice">{storageMessage}</p>{/if}
	</div>
	{#if choosing}
		<p class="privacy">Weather is optional. Use your location once, or search and select a city. Open-Meteo receives your IP address and selected coordinates, or your city search. Only the place and rounded coordinates are remembered in this browser, not your account. No tracking or automatic refresh.</p>
		<button type="button" onclick={locate} disabled={busy}>Use my location</button>
		<form onsubmit={search}>
			<label for={inputId}>City name</label>
			<div class="search"><input bind:this={cityInput} id={inputId} bind:value={query} oninput={editQuery} minlength="2" maxlength="100" required autocomplete="off" placeholder="Search for a city" /><button type="submit" disabled={busy || query.trim().length < 2}>Search</button></div>
		</form>
		{#if cities.length}
			<p>Select a city:</p>
			<ul>{#each cities as city (city.id)}<li><button type="button" onclick={() => select(city)}>{city.label}</button></li>{/each}</ul>
		{/if}
		{#if place}<button type="button" onclick={() => place && select(place, false)}>Use saved place</button>{/if}
	{:else}
		<div class="actions">
			<button bind:this={changeButton} type="button" onclick={change}>Change location</button>
			{#if !weather}<button type="button" disabled={busy} onclick={() => place && select(place, false)}>Retry weather</button>{/if}
		</div>
	{/if}
	{#if place || busy}<button type="button" onclick={clear}>{place ? 'Clear location' : 'Cancel'}</button>{/if}
	<p class="credit">Weather by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> · City data: <a href="https://www.geonames.org/" target="_blank" rel="noreferrer">GeoNames</a></p>
</section>

<style>
	.weather-panel { color: inherit; font: inherit; max-width: 34rem; padding: 1rem; border: 1px solid currentColor; border-radius: .35rem; background: var(--weather-panel-background, #fbf8ef); }
	p { margin: .35rem 0 .65rem; }
	.observation strong { font-size: 1.35em; }
	.privacy, .credit { font-size: .8em; line-height: 1.5; }
	.notice { font-size: .9em; }
	button, input { font: inherit; color: inherit; border: 1px solid currentColor; border-radius: .25rem; padding: .45rem .65rem; background: transparent; }
	button { cursor: pointer; margin: .2rem .3rem .2rem 0; }
	button:disabled { opacity: .55; cursor: default; }
	button:hover:not(:disabled) { background: #80623915; }
	button:focus-visible, input:focus-visible, a:focus-visible { outline: 2px solid currentColor; outline-offset: 3px; }
	form { margin: .7rem 0; }
	label { display: block; font-size: .85em; margin-bottom: .2rem; }
	.search { display: flex; gap: .35rem; flex-wrap: wrap; }
	input { min-width: 0; flex: 1 1 10rem; }
	ul { padding: 0; list-style: none; }
	li button { text-align: left; width: 100%; }
	.credit { margin-top: .8rem; }
</style>
