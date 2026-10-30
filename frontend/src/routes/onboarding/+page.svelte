<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { onMount } from 'svelte';
	import { buttonClass, labelClass, linkClass } from '#lib';
	import SourceManager from '../../lib/paper/SourceManager.svelte';
	import { onboardingProgress } from '../../lib/onboarding-progress';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	const working = $derived(
		data.stage === 'progress' && ['pending', 'running'].includes(data.job.status)
	);
	const failed = $derived(
		data.stage === 'progress' && ['failed', 'dead'].includes(data.job.status)
	);
	const progress = $derived(data.stage === 'progress' ? onboardingProgress(data.job.status) : null);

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

<main class="paper-screen font-serif">
<div class="paper-card">
	<header class="border-b-4 border-double border-(--pp-ink) pb-5 text-center">
		<p class={labelClass}>The Daily Tea</p>
		<h1 class="mt-3 font-display text-4xl font-black tracking-tight sm:text-5xl">
			{working ? 'Your first paper is on its way' : (data.paper?.name ?? 'Your paper')}
		</h1>
	</header>

	{#if data.stage === 'error'}
		<section class="mx-auto mt-10 max-w-2xl rounded-md border border-(--pp-red) p-5" role="alert">
			<h2 class="text-xl font-bold">We couldn’t load onboarding</h2>
			<p class="mt-2 text-sm">{data.message}</p>
			<a class={`${linkClass} mt-4 inline-block`} href="/onboarding">Try again</a>
		</section>
	{:else if data.stage === 'progress'}
		<section class="mx-auto mt-10 max-w-2xl" aria-live="polite">
			{#if working}
				<div class="rounded-md border border-(--pp-edge-2) bg-(--pp-deep) p-6">
					<p class={labelClass}>
						{progress?.label} · {progress?.percent}%
					</p>
					<p class="mt-3 text-lg">{progress?.detail}</p>
					<div
						class="mt-5 h-2 overflow-hidden rounded bg-(--pp-edge)"
						role="progressbar"
						aria-label="First edition workflow progress"
						aria-valuemin="0"
						aria-valuemax="100"
						aria-valuenow={progress?.percent ?? 0}
					>
						<div
							class="h-full bg-(--pp-tea) transition-[width] duration-500"
							style={`width: ${progress?.percent ?? 0}%`}
						></div>
					</div>
					<p class="mt-3 text-sm text-(--pp-ink-3)">
						Progress reflects job stages, not an exact time estimate. This page checks automatically and opens your paper when it’s ready.
					</p>
				</div>
			{:else if failed}
				<div class="rounded-md border border-(--pp-red) p-6" role="alert">
					<h2 class="text-xl font-bold">We couldn’t finish your first edition</h2>
					<p class="mt-2">Your paper and sources are saved. You can try composing again.</p>
					<form method="POST" action="?/createPaper" class="mt-5">
						<button class={buttonClass}>Try again</button>
					</form>
				</div>
			{:else}
				<div class="rounded-md border border-(--pp-edge-2) bg-(--pp-deep) p-6" role="status">
					<p>Your edition is ready. Opening it now…</p>
					<a class={`${linkClass} mt-3 inline-block`} href="/home">Go to your paper</a>
				</div>
			{/if}
		</section>
	{:else}
		<div class="mx-auto mt-8">
			<p class="text-center text-lg leading-relaxed text-(--pp-ink-2)">
				Here is your paper, with a starter mix of Substacks already added. Add or remove sources as
				you like, then build your first edition. You can change all of this later.
			</p>

			<SourceManager sources={data.sources} catalog={data.catalog} {form} />

			<section class="mt-8" aria-labelledby="create-title">
				<h2 id="create-title" class="sr-only">Build your first edition</h2>
				{#if form && form.action === 'createPaper'}
					<p class="mb-3 text-sm text-(--pp-red)" role="alert">{form.message}</p>
				{/if}
				<form method="POST" action="?/createPaper" class="flex flex-col items-center gap-4">
					<button class={buttonClass}>Create my paper</button>
					<a class={`${linkClass} text-sm`} href="/home">Skip to full settings</a>
				</form>
			</section>
		</div>
	{/if}
</div>
</main>
