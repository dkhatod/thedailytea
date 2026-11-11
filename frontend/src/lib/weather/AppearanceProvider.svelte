<script lang="ts">
	import { onMount } from 'svelte';
	import type { Snippet } from 'svelte';
	import { createAppearanceOwner, provideAppearance, type AppearanceState } from './appearance';
	import { homeWeather } from './context';
	import { createWeatherSession } from './session';
	import { resolveTime, type SolarState, type TimePreference } from './solar';

	let { children }: { children: Snippet } = $props();
	const weather = homeWeather();
	const state = $state<AppearanceState>({ value: 'auto', ready: false, busy: false, error: '', candidate: null });
	let preference: TimePreference = 'auto';
	let solar: SolarState | null = null;
	let timer: ReturnType<typeof setTimeout> | undefined;
	let session: ReturnType<typeof createWeatherSession> | undefined;
	let mounted = false;

	function update() {
		if (!mounted) return;
		clearTimeout(timer);
		const now = Date.now();
		if (solar && now >= solar.validUntil) {
			solar = null;
			void session?.restore();
		}
		const result = resolveTime(preference, solar, now);
		document.body.dataset.time = result.time;
		if (result.next !== null) timer = setTimeout(update, Math.max(1, result.next - now));
	}
	const owner = createAppearanceOwner(state, (value) => { preference = value; update(); });
	provideAppearance(owner);
	onMount(() => {
		mounted = true;
		let storage: Storage | null = null;
		try { storage = window.sessionStorage; } catch { /* Storage is optional. */ }
		const activeSession = createWeatherSession(storage, (value) => { solar = value; update(); });
		session = activeSession;
		if (weather) {
			weather.setSolarLocation = (location) => { session?.setLocation(location); };
			weather.getWeather = (location, signal) => activeSession.get(location, signal);
			weather.setSolar = (value) => { solar = value; update(); };
		}
		update();
		void owner.start();
		void session.restore();
		const visible = () => { if (document.visibilityState === 'visible') update(); };
		document.addEventListener('visibilitychange', visible);
		return () => {
			mounted = false;
			clearTimeout(timer);
			document.removeEventListener('visibilitychange', visible);
			owner.destroy();
			if (weather) { delete weather.setSolarLocation; delete weather.setSolar; delete weather.getWeather; }
		};
	});
</script>

{@render children()}
