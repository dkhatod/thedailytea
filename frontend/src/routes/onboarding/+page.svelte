<script lang="ts">
	import { goto, invalidateAll } from '$app/navigation';
	import { onMount } from 'svelte';
	import { buttonClass, linkClass } from '#lib';
	import SourceManager from '../../lib/paper/SourceManager.svelte';
	import SettingsPopup from '../../lib/settings/SettingsPopup.svelte';
	import SourceSetupCard from '../../lib/settings/SourceSetupCard.svelte';
	import type { FieldError } from '../../lib/settings/validate';
	import CreatePaperForm from './CreatePaperForm.svelte';
	import { pageLimitMessage } from '../../lib/paper/composeErrors';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();

	const setupResult = $derived(
		form && form.action === 'setupSource'
			? (form as { message?: string; errors?: FieldError[] })
			: null
	);

	function closeSetup(event?: MouseEvent) {
		event?.preventDefault();
		void goto('/onboarding');
	}

	const working = $derived(
		data.stage === 'progress' && ['pending', 'running'].includes(data.job.status)
	);
	const failed = $derived(
		data.stage === 'progress' && ['failed', 'dead'].includes(data.job.status)
	);

	// The preparing scene (root layout) is the UI for the build and the landing:
	// the load puts `reveal` on the data and the scene reads it, so the first
	// paint after "Create my paper" is the pour. This page only owns the setup
	// screen and the retry. It keeps the build moving by asking the server for
	// fresh job data; the scene follows that data, not a private copy.
	onMount(() => {
		let refreshing = false;
		const poll = async () => {
			if (!working || refreshing) return;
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

{#if failed}
	<main class="paper-screen font-serif">
		<div class="paper-card">
			<header class="border-b-4 border-double border-(--pp-ink) pb-5 text-center">
				<h1 class="mt-3 font-display text-4xl font-black tracking-tight sm:text-5xl">
					Your first paper is on its way
				</h1>
			</header>
			<section class="mx-auto mt-10 max-w-2xl" aria-live="polite">
				<div class="rounded-md border border-(--pp-red) p-6" role="alert">
					<h2 class="text-xl font-bold">We couldn’t finish your first edition</h2>
					<p class="mt-2">{(data.stage === 'progress' && pageLimitMessage(data.job.error?.code)) || 'Your paper and sources are saved. You can try composing again.'}</p>
					{#if data.stage === 'progress' && data.job.error?.code === 'edition_page_limit'}
						<a href="/sources" class={linkClass}>Review paper settings</a>
					{/if}
					<form method="POST" action="?/createPaper" class="mt-5">
						<button class={buttonClass}>Try again</button>
					</form>
				</div>
			</section>
		</div>
	</main>
{:else if data.stage === 'welcome' || data.stage === 'error'}
	<main class="paper-screen font-serif">
		<div class="paper-card">
			<header class="border-b-4 border-double border-(--pp-ink) pb-5 text-center">
				<h1 class="mt-3 font-display text-4xl font-black tracking-tight sm:text-5xl">
					{data.paper?.name ?? 'Your paper'}
				</h1>
			</header>

			{#if data.stage === 'error'}
				<section class="mx-auto mt-10 max-w-2xl rounded-md border border-(--pp-red) p-5" role="alert">
					<h2 class="text-xl font-bold">We couldn’t load onboarding</h2>
					<p class="mt-2 text-sm">{data.message}</p>
					<a class={`${linkClass} mt-4 inline-block`} href="/onboarding">Try again</a>
				</section>
			{:else}
				<div class="mx-auto mt-8">
					<p class="text-center text-lg leading-relaxed text-(--pp-ink-2)">
						Here is your paper, with a starter mix of sources. Choose what to follow, then build
						your first edition. You can change all of this later.
					</p>

					<SourceManager
						sources={data.sources}
						catalog={data.catalog}
						plugins={'plugins' in data ? data.plugins : []}
						showSourceList={false}
						{form}
					/>

					<CreatePaperForm
						sources={data.sources}
						message={form?.action === 'createPaper' ? form.message : undefined}
						selected={form?.action === 'createPaper' ? form.selectedSources : undefined}
					/>
				</div>
			{/if}
		</div>
	</main>
{/if}

{#if data.stage === 'welcome' && data.openSetup}
	<SettingsPopup onclose={() => closeSetup()}>
		{#key `${data.openSetup.id}:${data.setupLink ?? ''}`}
			<SourceSetupCard
				plugin={data.openSetup}
				link={data.setupLink ?? ''}
				result={setupResult}
				action="?/setupSource"
				closeHref="/onboarding"
				onclose={closeSetup}
			/>
		{/key}
	</SettingsPopup>
{/if}
