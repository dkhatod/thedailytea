<script lang="ts">
	import './layout.css';
	import '#lib/fonts/fonts.css';
	import favicon from '#lib/assets/favicon.svg';
	import type { LayoutProps } from './$types';
	import Mastbar from '#lib/layout/Mastbar.svelte';
	import { page } from '$app/state';
	import WeatherControl from '#lib/weather/WeatherControl.svelte';
	import { provideHomeWeather, type HomeWeather } from '../lib/weather/context';

	import { createDeliveryLifecycle, provideDeliveryLifecycle } from '../lib/delivery';

		provideDeliveryLifecycle(createDeliveryLifecycle(() => window.sessionStorage));
		const weather = $state<HomeWeather>({ theme: 'neutral', delivering: false });
	provideHomeWeather(weather);

	// A standalone desk (a notebook) renders its own chrome, not the paper's masthead,
	// and fills the viewport. The reader keeps the masthead — it *is* the paper.
	const DESK_PATHS = ['/notes', '/studies/notebook'];
	const desk = $derived(DESK_PATHS.some((p) => page.url.pathname === p || page.url.pathname.startsWith(`${p}/`)));

	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

{#if !desk && page.url.pathname !== '/login'}
<Mastbar inert={page.url.pathname === '/home' && weather.delivering}>
	{#snippet weatherControl()}
		{#if page.url.pathname === '/home'}
			<WeatherControl />
		{/if}
	{/snippet}
</Mastbar>
{/if}
<div class="app-content" class:auth-route={page.url.pathname === '/login' || page.url.pathname === '/register'} class:desk={desk}>
	{@render children()}
</div>

<style>
	/* Tab eligibility is browser-only. Keep SSR readable without JS and never
	   hide reduced-motion content while waiting for the hydration decision. */
	@media (scripting: enabled) and (prefers-reduced-motion: no-preference) {
		:global(body:has(.newsstand[data-delivery-pending='true']) .mastbar),
		:global(.newsstand[data-delivery-pending='true'] .homepage-content) {
			visibility: hidden;
		}
	}

	.app-content {
		--masthead-space: 14rem;
		padding-top: var(--masthead-space);
	}

	/* Reserve space inside the route surface so its background also paints
	   behind the transparent masthead, including Home's weather effects. */
	.app-content:has(> :global(.newsstand, .archive, .profile-desk)) {
		padding-top: 0;
	}

	.app-content > :global(.newsstand),
	.app-content > :global(.archive) {
		padding-top: var(--masthead-space);
	}

	.app-content > :global(.profile-desk) {
		padding-top: calc(var(--masthead-space) + 32px);
	}

	:global(body:has(.profile-desk, .reader-surface)) {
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
