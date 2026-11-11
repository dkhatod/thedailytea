<script lang="ts" module>
	export type { WeatherTheme } from './weather';
</script>

<script lang="ts">
	import { onMount } from 'svelte';
	import { fetchWeather } from './provider';
	import { locateDevice } from './device-location';
	import { searchForCities } from './city-search';
	import { createFocusPreserver } from './preserve-focus';
	import { homeWeather, type WeatherPanelProps } from './context';
	import { createPreferenceOwner, type WeatherMode } from './preferences';

	import { formatTemperature, locationRecord, MAX_AGE_MS, type City, type TemperatureUnit, type Weather, type WeatherLocation, type WeatherTheme } from './weather';

	let { onweather, onobservation, onunit, onlocation, fetchweather = fetchWeather }: WeatherPanelProps = $props();
	const inputId = $props.id();
	let place = $state<WeatherLocation | null>(null);
	let weather = $state<Weather | null>(null);
	let choosing = $state(true);
	let query = $state('');
	let cities = $state<City[]>([]);
	let busy = $state(false);
	let message = $state('');
	let storageMessage = $state('');
	let preferencesLoading = $state(true);
	let preferencesLoaded = false;
	const preferenceOwner = homeWeather()?.preferences ?? createPreferenceOwner();
	let writeToken = '';
	let saveRevision = 0;
	let preferenceGeneration = 0;
	let unit = $state<TemperatureUnit>('F');
		let mode: WeatherMode = 'manual';
	function chooseUnit(value: TemperatureUnit) {
		unit = value;
		onunit?.(value);
		persist();
	}
	let controller: AbortController | undefined;
		let reverseController: AbortController | undefined;
	let generation = 0;
	let expiry: ReturnType<typeof setTimeout> | undefined;
	let geoTimer: ReturnType<typeof setTimeout> | undefined;
	let mounted = false;
		let panel: HTMLElement | undefined = $state();
		let cityInput: HTMLInputElement | undefined = $state();
		let changeButton: HTMLButtonElement | undefined = $state();

		const preserveFocus = createFocusPreserver(() => mounted, () => panel, () => choosing ? cityInput : changeButton);

	function cancel() {
		generation += 1;
		controller?.abort();
		reverseController?.abort();
		clearTimeout(expiry);
		clearTimeout(geoTimer);
		busy = false;
		return generation;
	}
	function neutral() { weather = null; onweather?.('neutral'); onobservation?.(null); }
	function persist() {
		if (!preferencesLoaded) return;
		const revision = ++saveRevision;
		const preferenceTicket = preferenceGeneration;
		preferenceOwner.save({ location: place, unit, mode }, writeToken, (result) => {
			if (!mounted) return;
			if (preferenceTicket !== preferenceGeneration) {
				if (result !== 'saved') storageMessage = 'Some earlier weather changes could not be saved.';
				return;
			}
			if (revision !== saveRevision) return;
			if (result === 'session') {
				preferencesLoaded = false;
				writeToken = '';
				cancel(); neutral(); place = null; mode = 'manual'; choosing = true; cities = []; query = ''; message = '';
				onlocation?.(null);
				storageMessage = 'Your account session changed or expired. Weather changes were not saved. Reload to continue.';
			} else {
				storageMessage = result === 'saved' ? '' : 'Weather preferences could not be saved to your account. Your changes may not appear on another device.';
			}
		});
	}
	async function select(location: WeatherLocation, remember = true, selectedMode: WeatherMode = 'manual') {
		preserveFocus();
		const ticket = cancel();
		neutral();
		place = locationRecord(location.label, location.latitude, location.longitude);
		onlocation?.(place);
		if (remember) { mode = selectedMode; persist(); }
		choosing = false;
		cities = [];
		message = '';
		busy = true;
		controller = new AbortController();
		try {
			const result = await fetchweather(place, controller.signal);
			if (!mounted || ticket !== generation) return;
			preserveFocus();
			weather = result;
			onweather?.(result.theme);
			if (place) onobservation?.({ weather: result, place });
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
		preserveFocus();
		cancel(); neutral(); choosing = true; cities = []; message = '';
	}
	function clear() {
		preserveFocus();
		cancel(); neutral(); place = null; mode = 'manual'; choosing = true; cities = []; query = ''; message = ''; persist();
		onlocation?.(null);
	}
	function editQuery() {
		cancel(); cities = []; message = '';
	}
	function search(event: SubmitEvent) {
		event.preventDefault();
		void searchForCities(query, {
			cancel, neutral, current: ticket => mounted && ticket === generation,
			reset: () => { cities = []; message = ''; }, setController: value => { controller = value; },
			setCities: value => { cities = value; }, setMessage: value => { message = value; },
			setBusy: value => { busy = value; }
		});
	}
	function locate(restore = false) {
		if (!restore && preferencesLoaded) preferenceOwner.claimDeviceRefresh(writeToken);
		locateDevice({
			cancel, neutral, select, current: ticket => mounted && ticket === generation,
			reset: () => { cities = []; message = ''; }, getPlace: () => place,
			setMessage: value => { message = value; }, setBusy: () => { busy = true; },
			setTimer: value => { geoTimer = value; }, clearTimer: () => clearTimeout(geoTimer),
			getGeneration: () => generation, setReverseController: value => { reverseController = value; },
			updateLabel: (label, location) => {
				place = locationRecord(label, location.latitude, location.longitude);
				persist();
				if (weather) onobservation?.({ weather, place });
			}
		}, restore);
	}
	function refreshPreferences() {
		const ticket = ++preferenceGeneration;
		++saveRevision;
		preferencesLoaded = false;
		writeToken = '';
		preferencesLoading = true;
		cancel(); neutral(); place = null; mode = 'manual'; choosing = true; cities = []; query = ''; message = '';
		unit = 'F';
		onunit?.(unit);
		onlocation?.(null);
		storageMessage = '';
		void preferenceOwner.load().then((preferences) => {
			if (!mounted || ticket !== preferenceGeneration) return;
			preferencesLoaded = true;
			writeToken = preferences.writeToken;
			mode = preferences.mode;
			unit = preferences.unit;
			onunit?.(unit);
			if (preferences.location) {
				place = preferences.location;
				if (mode === 'device' && preferenceOwner.claimDeviceRefresh(writeToken)) locate(true);
				else void select(preferences.location, false);
			}
		}).catch(() => {
			if (mounted && ticket === preferenceGeneration) storageMessage = 'Account weather preferences could not be loaded. Changes are for this visit only. Reload to try again.';
		}).finally(() => { if (mounted && ticket === preferenceGeneration) preferencesLoading = false; });
	}
	onMount(() => {
		mounted = true;
		const unsubscribe = preferenceOwner.subscribe(refreshPreferences);
		refreshPreferences();
		return () => { mounted = false; ++preferenceGeneration; unsubscribe(); cancel(); onweather?.('neutral'); onobservation?.(null); };
	});
</script>

<section bind:this={panel} class="weather-panel" aria-label="Local weather">
	<div class="panel-heading"><span>Local weather</span><div class="unit-toggle" role="group" aria-label="Temperature unit">
		<button type="button" aria-label="Fahrenheit" aria-pressed={unit === 'F'} disabled={preferencesLoading} onclick={() => chooseUnit('F')}>°F</button>
		<button type="button" aria-label="Celsius" aria-pressed={unit === 'C'} disabled={preferencesLoading} onclick={() => chooseUnit('C')}>°C</button>
	</div></div>
	<div aria-live="polite" aria-atomic="true">
		{#if weather && place}
			<p class="observation"><strong>{formatTemperature(weather.temperature, unit)}</strong> · {weather.condition}</p>
			<p class="location-meta">{place.label} · Observed <time datetime={new Date(weather.observedAt).toISOString()}>{new Date(weather.observedAt).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })}</time></p>
		{:else if busy}
			<p>Looking up {choosing ? 'your place' : 'weather'}…</p>
		{:else}
			<p>{place ? `Weather for ${place.label}` : 'A little weather with your paper?'}</p>
		{/if}
		{#if message}<p class="notice">{message}</p>{/if}
		{#if storageMessage}<p class="notice">{storageMessage}</p>{/if}
		{#if preferencesLoading}<p>Loading account weather preferences…</p>{/if}
	</div>
	{#if choosing}
		<p class="privacy">Choose a city or use your device location. Device location is requested once when you return, not continuously. If unavailable, your saved place is used. Open-Meteo receives your IP and rounded coordinates or search. BigDataCloud receives your IP and rounded device coordinates to find a place name. Your place, location choice and temperature unit are saved to your account.</p>
		<button class="location-action" type="button" onclick={() => locate()} disabled={busy || preferencesLoading}><svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.2" aria-hidden="true"><circle cx="8" cy="8" r="4"/><circle cx="8" cy="8" r="1"/><path d="M8 1v2m0 10v2M1 8h2m10 0h2"/></svg>Use my location</button>
		<form onsubmit={search}>
			<label for={inputId}>City name</label>
			<div class="search"><input bind:this={cityInput} id={inputId} bind:value={query} oninput={editQuery} minlength="2" maxlength="100" required disabled={preferencesLoading} autocomplete="off" placeholder="Search for a city" /><button class="search-action" type="submit" disabled={busy || preferencesLoading || query.trim().length < 2}>Search</button></div>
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
	{#if place || busy}<button class="clear-action" type="button" onclick={clear}>{place ? 'Clear location' : 'Cancel'}</button>{/if}
	<p class="credit">Weather by <a href="https://open-meteo.com/" target="_blank" rel="noreferrer">Open-Meteo</a> · City data: <a href="https://www.geonames.org/" target="_blank" rel="noreferrer">GeoNames</a></p>
</section>

<style>
	.weather-panel { color: #5c4a3d; font: 12px/1.5 system-ui, sans-serif; padding: 18px; border: 1px solid #ded5c6; border-radius: 8px; background: var(--weather-panel-background, #fbf9f4); }
	p { margin: 0 0 10px; }
	.panel-heading { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
	.panel-heading > span { font-size: 10px; font-weight: 600; letter-spacing: .08em; text-transform: uppercase; color: #786758; }
	.unit-toggle { display: inline-flex; padding: 2px; border: 1px solid #ded5c6; border-radius: 5px; background: #f0ebe2; }
	.unit-toggle button { min-width: 29px; min-height: 24px; padding: 2px 6px; line-height: 20px; font-size: 11px; }
	.unit-toggle button[aria-pressed='true'] { background: #fbf9f4; color: #2a1a10; box-shadow: 0 1px 3px #3f241715; }
	.observation { color: #2a1a10; margin-bottom: 4px; }
	.observation strong { font: 600 26px/1.2 'Source Serif 4', Georgia, serif; letter-spacing: -.04em; margin-right: 4px; }
	.location-meta { color: #786758; font-size: 11px; line-height: 1.6; margin-bottom: 14px; }
	.privacy { font-size: 11px; color: #786758; line-height: 1.6; margin-bottom: 8px; }
	.notice { font-size: 11px; padding-left: 9px; border-left: 2px solid #b99976; }
	button, input { font: inherit; color: inherit; border-radius: 4px; }
	button { display: inline-flex; align-items: center; gap: 6px; min-height: 28px; padding: 4px 6px; border: 0; background: none; cursor: pointer; font-size: 11px; line-height: 20px; text-underline-offset: 3px; }
	button:disabled { opacity: .45; cursor: default; }
	button:hover:not(:disabled) { color: #2a1a10; background: #a9825a12; }
	button:focus-visible, input:focus-visible, a:focus-visible { outline: 2px solid #7f3925; outline-offset: 3px; }
	.location-action { padding-left: 0; }
	.actions { display: inline-flex; gap: 8px; margin-left: -6px; }
	.clear-action { color: #786758; margin-left: 8px; }
	form { margin: 12px 0; }
	label { display: block; font-size: 10px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; margin-bottom: 6px; color: #786758; }
	.search { display: flex; gap: 6px; }
	input { min-width: 0; width: 100%; flex: 1; height: 32px; padding: 6px 9px; border: 1px solid #ded5c6; background: #fffdf8; font-size: 12px; }
	input::placeholder { color: #928576; }
	.search-action { padding: 5px 10px; background: #eee7dc; border: 1px solid #ded5c6; }
	ul { padding: 0; margin: 4px 0 10px; list-style: none; max-height: 180px; overflow-y: auto; }
	li + li { border-top: 1px solid #e9e1d5; }
	li button { text-align: left; width: 100%; padding: 7px 6px; }
	.credit { margin: 14px 0 0; padding-top: 10px; border-top: 1px solid #e9e1d5; color: #786758; font-size: 10px; }
	.credit a { text-decoration-color: #c6b7a2; text-underline-offset: 2px; }
	@media (pointer: coarse) { button, .unit-toggle button { min-height: 44px; } input { height: 40px; } }
</style>
