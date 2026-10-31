<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { onMount } from 'svelte';
	import { buttonClass } from '#lib';
	import { onboardingProgress } from '../../lib/onboarding-progress';
	import { sendRevealEvent } from '../../lib/reveal';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();

	const working = $derived(
		data.stage === 'progress' && ['pending', 'running'].includes(data.job.status)
	);
	const failed = $derived(
		data.stage === 'progress' && ['failed', 'dead'].includes(data.job.status)
	);
	const progress = $derived(data.stage === 'progress' ? onboardingProgress(data.job.status) : null);

	// The preparing scene (in the root layout) is this page's UI while the job
	// runs and the moment it lands; the ready section in the template is the
	// fallback without JavaScript.
	// The preparing scene lives in the root layout; this effect is the page's
	// voice to it.
	$effect(() => {
		if (data.stage === 'progress' && working) {
			sendRevealEvent({ type: 'steep', status: progress?.detail ?? '' });
		} else if (data.stage === 'progress' && failed) {
			sendRevealEvent({ type: 'cancel' });
		} else if (data.stage === 'ready' && data.readerPath) {
			sendRevealEvent({ type: 'ready', target: data.readerPath });
		}
	});

	onMount(() => {
		let refreshing = false;
		const poll = async () => {
			if (
				refreshing ||
				data.stage !== 'progress' ||
				!['pending', 'running'].includes(data.job.status)
			) return;
			refreshing = true;
			try {
				await invalidateAll();
			} catch {
				// A transient refresh failure should not stop the next poll.
			} finally {
				refreshing = false;
			}
		};
		const timer = window.setInterval(() => void poll(), 2000);
		return () => window.clearInterval(timer);
	});
</script>

	<svelte:head>
		<title>{working ? 'Preparing your paper' : 'Welcome · The Daily Tea'}</title>
	</svelte:head>

<main class="mx-auto min-h-screen max-w-4xl px-5 py-10 font-serif text-stone-900 sm:py-16">
	<header class="border-b-4 border-double border-stone-800 pb-5 text-center">

		<h1 class="mt-3 text-4xl font-bold tracking-tight sm:text-5xl">
			{working ? 'Your first paper is on its way' : 'A paper to start with'}
		</h1>
	</header>

	{#if data.stage === 'error'}
		<section class="mx-auto mt-10 max-w-2xl rounded border border-red-300 bg-red-50 p-5" role="alert">
			<h2 class="text-xl font-bold">We couldn’t load onboarding</h2>
			<p class="mt-2 text-sm">{data.message}</p>
			<a class="mt-4 inline-block underline" href="/onboarding">Try again</a>
		</section>
	{:else if data.stage === 'progress'}
		<section class="mx-auto mt-10 max-w-2xl" aria-live="polite">
			{#if working}
				<div class="rounded border border-stone-300 bg-amber-50 p-6">
					<p class="text-sm tracking-wide text-stone-600 uppercase">
						{progress?.label} · {progress?.percent}%
					</p>
					<p class="mt-3 text-lg">{progress?.detail}</p>
					<div
						class="mt-5 h-2 overflow-hidden rounded bg-stone-200"
						role="progressbar"
						aria-label="First edition workflow progress"
						aria-valuemin="0"
						aria-valuemax="100"
						aria-valuenow={progress?.percent ?? 0}
					>
						<div
							class="h-full bg-amber-700 transition-[width] duration-500"
							style={`width: ${progress?.percent ?? 0}%`}
						></div>
					</div>
					<p class="mt-3 text-sm text-stone-600">
						Progress reflects job stages, not an exact time estimate. This page checks automatically and opens your paper when it’s ready.
					</p>
				</div>
			{:else if failed}
				<div class="rounded border border-red-300 bg-red-50 p-6" role="alert">
					<h2 class="text-xl font-bold">We couldn’t finish your first edition</h2>
					<p class="mt-2">Your paper and sources are saved. You can try composing again.</p>
					<form method="POST" action="?/skipSetup" class="mt-5">
						<button class={buttonClass}>Try again</button>
					</form>
				</div>
			{/if}
		</section>
	{:else if data.stage === 'ready'}
		<section class="mx-auto mt-10 max-w-2xl" aria-live="polite">
			<div class="rounded border border-stone-300 bg-stone-50 p-6" role="status">
				<p>Your paper is ready.</p>
				<a class="mt-3 inline-block underline" href={data.readerPath}>Go to your paper</a>
			</div>
		</section>
	{:else}
		<div class="mx-auto mt-8 max-w-3xl">
			<p class="text-center text-lg leading-relaxed text-stone-700">
				Skip choosing preferences and we’ll create your own newspaper with a starter mix of Substacks.
				You can change your sources and paper settings later.
			</p>

			<section class="mt-8 border-y border-stone-400 py-5" aria-labelledby="starter-sources">
				<div class="flex flex-wrap items-baseline justify-between gap-2">
					<h2 id="starter-sources" class="text-2xl font-bold">The starter set</h2>

				</div>
				<ul class="mt-4 grid gap-x-8 gap-y-3 sm:grid-cols-2">
					{#each data.sources as source (source.alias)}
						<li class="border-b border-stone-200 pb-2">
							<p class="font-bold">{source.name}</p>
						<p class="text-sm capitalize text-stone-600">{source.genre}</p>
						<a class="text-xs text-stone-500 underline" href={source.feed_url} target="_blank" rel="noreferrer">RSS feed</a>
						</li>
					{/each}
				</ul>
			</section>

			{#if data.stage === 'confirm'}
				<section class="mt-8 rounded border-2 border-stone-800 bg-amber-50 p-5" aria-labelledby="confirm-title">
					<h2 id="confirm-title" class="text-xl font-bold">Create your default paper?</h2>
					<p class="mt-2 text-sm leading-relaxed">
						We’ll make a paper just for your account, add these six sources, use the front-page layout and a weekday 7:00 schedule in your timezone, then build its first edition.
						It may take a little while. You can change the schedule, layout, and sources later.
					</p>
					{#if form && 'message' in form}
						<p class="mt-3 text-sm text-red-800" role="alert">{form.message}</p>
					{/if}
					<form method="POST" action="?/skipSetup" class="mt-5 flex flex-wrap gap-3">
						<button class={buttonClass}>Create my paper</button>
						<a class="rounded border border-stone-500 px-4 py-2 text-sm font-semibold" href="/onboarding">Not now</a>
					</form>
				</section>
			{:else}
				<div class="mt-8 flex flex-col items-center gap-4">
					<a class={buttonClass} href="/onboarding?confirm=skip">Skip setup and create my paper</a>
					<a class="text-sm font-semibold underline" href="/sources">Skip to full settings</a>
				</div>
			{/if}
		</div>
	{/if}
</main>
