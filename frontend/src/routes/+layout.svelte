<script lang="ts">
	import './layout.css';
	import '#lib/fonts/fonts.css';
	import favicon from '#lib/assets/favicon.svg';
	import type { LayoutProps } from './$types';
	import Mastbar from '#lib/layout/Mastbar.svelte';
	import { afterNavigate } from '$app/navigation';
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import WeatherControl from '#lib/weather/WeatherControl.svelte';
	import { provideHomeWeather, type HomeWeather } from '../lib/weather/context';

	import { createDeliveryLifecycle, provideDeliveryLifecycle } from '../lib/delivery';
	import {
		HOLD_MS,
		LIFT_MS,
		initialReveal,
		reducedMotion,
		sendRevealEvent,
		type Reveal,
		type RevealEvent
	} from '../lib/reveal';
	import RevealCurtain from '../lib/onboarding/RevealCurtain.svelte';
	import { goto } from '$app/navigation';

		provideDeliveryLifecycle(createDeliveryLifecycle(() => window.sessionStorage));
		const weather = $state<HomeWeather>({ theme: 'neutral', delivering: false });
	provideHomeWeather(weather);

	// The preparing scene lives here, not in the onboarding page: it has to
	// survive the navigation it ends with (the layout outlives both pages).
	// The onboarding page drives this state with `sendRevealEvent`; the
	// listeners below are plain event handlers, and this is the layout's own
	// `$state`, so the scene renders from the most reliable reactive path
	// this version of Svelte has (a page effect and the layout's local
	// state; the store and shared-object crossings are flaky under load).
	const reveal = $state<Reveal>(initialReveal());
	let departure: ReturnType<typeof setTimeout> | null = null;

	function stopDeparture() {
		if (departure) clearTimeout(departure);
		departure = null;
	}

	function abortReveal() {
		stopDeparture();
		reveal.phase = 'idle';
		reveal.target = null;
		reveal.departing = false;
	}

	function cancelReveal() {
		if (reveal.phase === 'lifting') return;
		abortReveal();
	}

	function scheduleDeparture() {
		stopDeparture();
		departure = setTimeout(() => void depart(), reducedMotion() ? 0 : HOLD_MS);
	}

	async function depart() {
		const target = reveal.target;
		if (!target) return;
		// Arm the guard before navigating: the navigation's afterNavigate fires
		// around the same time the reveal starts lifting.
		reveal.departing = true;
		try {
			await goto(target);
			reveal.phase = 'lifting';
		} catch {
			// The paper could not be opened: drop the curtain so the error
			// underneath is visible.
			abortReveal();
			return;
		}
		setTimeout(abortReveal, reducedMotion() ? 0 : LIFT_MS);
	}

	onMount(() => {
		const onReveal = (e: Event) => {
			const detail = (e as CustomEvent).detail as RevealEvent;
			if (detail.type === 'cancel') {
				cancelReveal();
				return;
			}
			if (reveal.phase === 'lifting') return;
			if (detail.type === 'steep') {
				reveal.phase = 'steeping';
				reveal.status = detail.status ?? '';
			} else if (detail.type === 'ready' && detail.target) {
				reveal.phase = 'ready';
				reveal.target = detail.target;
				scheduleDeparture();
			}
		};
		window.addEventListener('tdt:reveal', onReveal);
		return () => {
			window.removeEventListener('tdt:reveal', onReveal);
			stopDeparture();
		};
	});

	// The reveal's own navigation lands on the reader; any other navigation
	// leaves the onboarding flow and drops the scene.
	afterNavigate((nav) => {
		const to = nav.to?.url.pathname;
		if (!to) return;
		if (reveal.phase === 'lifting') {
			if (!reveal.target || to !== new URL(reveal.target, window.location.origin).pathname) {
				abortReveal(); // the user moved away mid-lift
			}
			return;
		}
		if (reveal.departing) return;
		if (!to.startsWith('/onboarding') && (reveal.phase === 'steeping' || reveal.phase === 'ready')) {
			cancelReveal();
		}
	});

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
<Mastbar inert={(page.url.pathname === '/home' && weather.delivering) || reveal.phase !== 'idle'}>
	{#snippet weatherControl()}
		{#if page.url.pathname === '/home'}
			<WeatherControl />
		{/if}
	{/snippet}
</Mastbar>
{/if}
<div class="app-content" class:auth-route={page.url.pathname === '/login' || page.url.pathname === '/register'} class:desk={desk} inert={reveal.phase !== 'idle'}>
	{@render children()}
</div>

{#if reveal.phase !== 'idle'}
	<RevealCurtain {reveal} />
{/if}

<style>
	/* While the preparing scene is on screen the page behind it cannot scroll.
	   The element only exists with JavaScript, so no scripting gate is needed. */
	:global(html:has(.preparing-scene)) {
		overflow: hidden;
	}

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
	.app-content:has(> :global(.newsstand, .archive, .profile-desk, .sources-desk, .paper-screen)) {
		padding-top: 0;
	}

	.app-content > :global(.newsstand),
	.app-content > :global(.archive),
	.app-content > :global(.sources-desk),
	.app-content > :global(.paper-screen) {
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
