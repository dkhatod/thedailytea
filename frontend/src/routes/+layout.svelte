<script lang="ts">
	import './layout.css';
	import '#lib/fonts/fonts.css';
	import favicon from '#lib/assets/favicon.svg';
	import type { LayoutProps } from './$types';
	import Mastbar from '#lib/layout/Mastbar.svelte';
	import { page } from '$app/state';
	import WeatherControl from '#lib/weather/WeatherControl.svelte';
		import WeatherBackdrop from '#lib/weather/WeatherBackdrop.svelte';
	import { isWeatherPage, provideHomeWeather, type HomeWeather } from '../lib/weather/context';
	import AppearanceProvider from '#lib/weather/AppearanceProvider.svelte';
	import './night.css';

	import { createDeliveryLifecycle, provideDeliveryLifecycle } from '../lib/delivery';
	import { createRevealLifecycle } from './reveal-lifecycle.svelte';
	import RevealCurtain from '../lib/onboarding/RevealCurtain.svelte';

	provideDeliveryLifecycle(createDeliveryLifecycle(() => window.sessionStorage));
	const weather = $state<HomeWeather>({ theme: 'neutral', delivering: false });
	provideHomeWeather(weather);

	const reveal = createRevealLifecycle();
	const shown = $derived(reveal.shown);
	const phase = $derived(reveal.phase);

	// A route that signs you in shows the paper as its own scene: no masthead, no nav, no
	// weather behind the card. One name for it, because the class and the chrome must agree —
	// `/register` was in the class and not in the guard, so the sign-up card sat over the
	// homepage's masthead and nav (a reader's screenshot, 2026-12-02).
	const authRoute = $derived(
		page.url.pathname === '/login' || page.url.pathname === '/register'
	);

	// Standalone workspaces and edition readers supply their own navigation.
	const DESK_PATHS = ['/notes'];
	const desk = $derived(
		DESK_PATHS.some((p) => page.url.pathname === p || page.url.pathname.startsWith(`${p}/`))
	);

	const weatherPage = $derived(isWeatherPage(page.url.pathname, page.route.id));
	// The recipe box is a workspace too: writing a recipe needs the room, and a
	// fifth primary destination would crowd the four the paper already has.
	const settingsWorkspace = $derived(
		page.route.id === '/papers/[slug]/settings' || page.route.id === '/papers/[slug]/atlas' || page.route.id === '/recipes'
	);
	const editionReader = $derived(page.route.id === '/papers/[slug]/editions/[number]' || page.route.id === '/papers/[slug]/editions/[number]/print');
	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<AppearanceProvider>
{#if !desk && !settingsWorkspace && !editionReader && !authRoute && page.url.pathname !== '/onboarding'}
<Mastbar inert={(page.url.pathname === '/home' && weather.delivering) || phase !== 'idle'}>
	{#snippet weatherControl()}
		{#if weatherPage}
			<WeatherControl />
		{/if}
	{/snippet}
</Mastbar>
{/if}
<div class="app-content" class:weather-ground={weatherPage} data-weather={weatherPage ? weather.theme : undefined} class:auth-route={authRoute} class:onboarding={page.url.pathname === '/onboarding'} class:desk={desk} class:settings-workspace={settingsWorkspace || editionReader} inert={phase !== 'idle'}>
	{#if weatherPage}<WeatherBackdrop theme={weather.theme} />{/if}
	{@render children()}
</div>

{#if phase !== 'idle' && shown}
	<RevealCurtain {phase} work={shown.work} target={shown.target} />
{/if}
</AppearanceProvider>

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
