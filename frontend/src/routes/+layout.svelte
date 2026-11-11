<script lang="ts">
	import './layout.css';
	import '#lib/fonts/fonts.css';
	import favicon from '#lib/assets/favicon.svg';
	import type { LayoutProps } from './$types';
	import Mastbar from '#lib/layout/Mastbar.svelte';
	import { onDestroy } from 'svelte';
	import { page } from '$app/state';
	import WeatherControl from '#lib/weather/WeatherControl.svelte';
		import WeatherBackdrop from '#lib/weather/WeatherBackdrop.svelte';
	import { provideHomeWeather, type HomeWeather } from '../lib/weather/context';

	import { createDeliveryLifecycle, provideDeliveryLifecycle } from '../lib/delivery';
	import { HOLD_MS, LIFT_MS, reducedMotion, type RevealPhase } from '../lib/reveal';
	import { sceneFrom, type SceneData } from '../lib/onboarding/work';
	import RevealCurtain from '../lib/onboarding/RevealCurtain.svelte';
	import { goto } from '$app/navigation';

	provideDeliveryLifecycle(createDeliveryLifecycle(() => window.sessionStorage));
	const weather = $state<HomeWeather>({ theme: 'neutral', delivering: false });
	provideHomeWeather(weather);

	// The preparing scene lives here, not in the onboarding page: it has to
	// survive the navigation it ends with (the layout outlives both pages).
	//
	// What the scene shows comes from the route's own data. `/onboarding` puts a
	// `reveal` on it and the scene renders from that in the server HTML, so the
	// first paint after "Create my paper" is the pour — not a progress card that
	// hydration later replaces. Every other route has no `reveal`, which is how
	// the scene leaves.
	const scene = $derived(sceneFrom(page.data));

	// The departure is the layout's own episode: a ready scene holds, navigates,
	// lifts, and only then lets go. `held` freezes the ready snapshot, because
	// the reader's data has no `reveal` and the scene must not vanish mid-lift.
	type Departure = 'none' | 'holding' | 'navigating' | 'lifting' | 'done';
	let departure = $state<Departure>('none');
	let held = $state<SceneData | null>(null);

	const shown = $derived(departure === 'none' ? scene : held);
	const phase = $derived<RevealPhase>(
		departure === 'lifting' ? 'lifting' : (shown?.phase ?? 'idle')
	);

	function stopDeparture() {
		if (departureTimer) clearTimeout(departureTimer);
		departureTimer = null;
	}

	/** Drop the scene: the edition failed, the reader left, or the lift finished. */
	function release() {
		stopDeparture();
		departure = 'done';
		held = null;
	}

	async function depart(target: string) {
		// Arm before navigating: the reader's data replaces this route's while the
		// navigation is in flight, and the snapshot is what keeps the scene up.
		departure = 'navigating';
		try {
			// Replace, not push: the build URL (`?job=`/`?build=`) is consumed by
			// the pour. Pushing would leave it in history, and going back would
			// replay the ready sheet and navigate forward again.
			await goto(target, { replaceState: true });
		} catch {
			// The paper could not be opened: let the scene go so the error under it
			// is visible.
			release();
			return;
		}
		departure = 'lifting';
		departureTimer = setTimeout(
			() => {
				departure = 'done';
				held = null;
			},
			reducedMotion() ? 0 : LIFT_MS
		);
	}

	// The happy path: a ready scene holds so the pour can land, then departs.
	// No cleanup here on purpose — this effect re-runs the moment it sets
	// `departure`, and a cleanup would cancel the hold it just armed. The hold is
	// cancelled by the effect below, which is the only case that needs it.
	$effect(() => {
		if (departure !== 'none' || scene?.phase !== 'ready' || !scene.target) return;
		const ready = scene;
		held = ready;
		departure = 'holding';
		departureTimer = setTimeout(() => {
			departureTimer = null;
			void depart(ready.target as string);
		}, reducedMotion() ? 0 : HOLD_MS);
	});

	// The reader left, or the build failed, while the sheet was waiting.
	$effect(() => {
		if (departure === 'holding' && !scene) release();
	});

	// A finished episode is over, not forever: opening the build URL again (a
	// retry, a refresh, a back navigation) starts a new one.
	$effect(() => {
		if (departure === 'done' && scene) {
			departure = 'none';
			held = null;
		}
	});

	let departureTimer: ReturnType<typeof setTimeout> | null = null;
	onDestroy(stopDeparture);

	// Standalone workspaces and edition readers supply their own navigation.
	const DESK_PATHS = ['/notes'];
	const desk = $derived(
		DESK_PATHS.some((p) => page.url.pathname === p || page.url.pathname.startsWith(`${p}/`))
	);

	const weatherPage = $derived(['/home', '/archive', '/profile', '/sources'].includes(page.url.pathname));
	// The recipe box is a workspace too: writing a recipe needs the room, and a
	// fifth primary destination would crowd the four the paper already has.
	const settingsWorkspace = $derived(
		page.route.id === '/papers/[slug]/settings' || page.route.id === '/recipes'
	);
	const editionReader = $derived(page.route.id === '/papers/[slug]/editions/[number]');
	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

{#if !desk && !settingsWorkspace && !editionReader && page.url.pathname !== '/login' && page.url.pathname !== '/onboarding'}
<Mastbar inert={(page.url.pathname === '/home' && weather.delivering) || phase !== 'idle'}>
	{#snippet weatherControl()}
		{#if weatherPage}
			<WeatherControl />
		{/if}
	{/snippet}
</Mastbar>
{/if}
<div class="app-content" class:weather-ground={weatherPage} data-weather={weatherPage ? weather.theme : undefined} class:auth-route={page.url.pathname === '/login' || page.url.pathname === '/register'} class:onboarding={page.url.pathname === '/onboarding'} class:desk={desk} class:settings-workspace={settingsWorkspace || editionReader} inert={phase !== 'idle'}>
	{#if weatherPage}<WeatherBackdrop theme={weather.theme} />{/if}
	{@render children()}
</div>

{#if phase !== 'idle' && shown}
	<RevealCurtain {phase} work={shown.work} target={shown.target} />
{/if}

<style>
	/* While the preparing scene is on screen the page behind it cannot scroll.
	   The element only exists with JavaScript, so no scripting gate is needed. */
	:global(html:has(.preparing-scene)) {
		overflow: hidden;
	}

	:global(body:has(.delivery-scene.play) .mastbar) {
		visibility: hidden;
		opacity: 0;
	}

	:global(body:has(.delivery-scene.play.done) .mastbar) {
		visibility: visible;
		opacity: 1;
		transition: opacity 0.7s;
	}

	/* Tab eligibility is browser-only. Keep SSR readable without JS and never
	   hide reduced-motion content while waiting for the hydration decision. */
	@media (scripting: enabled) and (prefers-reduced-motion: no-preference) {
		:global(body:has(.newsstand[data-delivery-pending='true']) .mastbar),
		:global(.newsstand[data-delivery-pending='true'] .homepage-content) {
			visibility: hidden;
		}
	}

	.weather-ground {
		--weather-paper: #f6f2ea;
		position: relative;
		isolation: isolate;
		min-height: 100vh;
		background: radial-gradient(ellipse at 20% 0%, #fffaf0, transparent 60%), radial-gradient(ellipse at 100% 100%, #e9dfcc, transparent 55%), var(--weather-paper);
	}
	.weather-ground[data-weather='cloudy'], .weather-ground[data-weather='rain'] { --weather-paper: #eeebe4; }
	.weather-ground[data-weather='heat'] { --weather-paper: #f6e6c8; }
	.weather-ground[data-weather='thunder'] { --weather-paper: #e8e8e3; }
	.weather-ground[data-weather='snow'], .weather-ground[data-weather='blizzard'] { --weather-paper: #f1f4f5; }
	.weather-ground[data-weather='fog'] { --weather-paper: #eeeee8; }
	.weather-ground[data-weather='wind'] { --weather-paper: #efede5; }
	.weather-ground > :global(.newsstand),
		.weather-ground > :global(.archive),
		.weather-ground > :global(.profile-desk),
		.weather-ground > :global(.sources-desk) { position: relative; z-index: 1; background: transparent; }

	.app-content.settings-workspace { --masthead-space: 0rem; }
	.app-content {
		--masthead-space: 14rem;
		padding-top: var(--masthead-space);
	}

	/* Reserve space inside the route surface so its background also paints
	   behind the transparent masthead, including Home's weather effects. */
	.app-content:has(
		> :global(.newsstand, .archive, .profile-desk, .sources-desk, .recipe-desk, .paper-screen, .paper-ground)
	) {
		padding-top: 0;
	}

	.app-content > :global(.newsstand),
	.app-content > :global(.archive),
	.app-content > :global(.sources-desk),
	.app-content > :global(.recipe-desk),
	.app-content > :global(.paper-screen),
	.app-content > :global(.paper-ground) {
		padding-top: var(--masthead-space);
	}

	.app-content.onboarding > :global(.paper-screen) {
		padding-top: 40px;
	}

	.app-content > :global(.profile-desk) {
		padding-top: calc(var(--masthead-space) + 32px);
	}

	:global(body:has(.reader-surface)) {
		--masthead-ink: #f5efe3;
	}

	.app-content.auth-route {
		padding-top: 0;
	}

	/* A standalone desk owns the full viewport; reserve no masthead space for it. */
	.app-content.desk {
		padding-top: 0;
	}

	@media (max-width: 640px) {
		.app-content {
			--masthead-space: 16rem;
		}
	}
</style>
