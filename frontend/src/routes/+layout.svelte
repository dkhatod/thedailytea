<script lang="ts">
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import type { LayoutProps } from './$types';
	import Mastbar from '#lib/layout/Mastbar.svelte';
	import { page } from '$app/state';
	import WeatherControl from '#lib/weather/WeatherControl.svelte';
	import { provideHomeWeather, type HomeWeather } from '../lib/weather/context';

	const weather = $state<HomeWeather>({ theme: 'neutral', delivering: false });
	provideHomeWeather(weather);

	let { children }: LayoutProps = $props();
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<Mastbar inert={page.url.pathname === '/home' && weather.delivering}>
	{#snippet weatherControl()}
		{#if page.url.pathname === '/home'}
			<WeatherControl />
		{/if}
	{/snippet}
</Mastbar>
<div class="app-content" class:auth-route={page.url.pathname === '/login' || page.url.pathname === '/register'}>
	{@render children()}
</div>

<style>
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

	@media (max-width: 640px) {
		.app-content {
			--masthead-space: 16rem;
		}
	}
</style>
