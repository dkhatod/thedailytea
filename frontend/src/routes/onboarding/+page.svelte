<script lang="ts">
	import { invalidateAll } from '$app/navigation';
	import { onMount } from 'svelte';
	import { buttonClass, linkClass } from '#lib';
	import SourcesStep from '../../lib/onboarding/SourcesStep.svelte';
	import DeliveryStep from '../../lib/onboarding/DeliveryStep.svelte';
	import ReviewStep from '../../lib/onboarding/ReviewStep.svelte';
	import { STEPS, stepPath } from '../../lib/onboarding/steps';
	import { pageLimitMessage } from '../../lib/paper/composeErrors';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();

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
	<title>{working ? 'Preparing your paper' : data.stage === 'welcome' ? `Set up: ${data.place.label} · The Daily Tea` : 'Welcome · The Daily Tea'}</title>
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
					<p class="mt-2">{(data.stage === 'progress' && pageLimitMessage(data.job.error)) || 'Your paper and sources are saved. You can try composing again.'}</p>
					{#if data.stage === 'progress' && data.job.error === 'edition_page_limit'}
						<a href="/sources" class={linkClass}>Review paper settings</a>
					{/if}
					<form method="POST" action="?/createPaper" class="mt-5">
						<button class={buttonClass}>Try again</button>
					</form>
				</div>
			</section>
		</div>
	</main>
{:else if data.stage === 'error'}
	<main class="paper-screen font-serif">
		<div class="paper-card">
			<section class="mx-auto mt-10 max-w-2xl rounded-md border border-(--pp-red) p-5" role="alert">
				<h2 class="text-xl font-bold">We couldn’t load setup</h2>
				<p class="mt-2 text-sm">{data.message}</p>
				<a class={`${linkClass} mt-4 inline-block`} href="/onboarding">Try again</a>
			</section>
		</div>
	</main>
{:else if data.stage === 'welcome'}
	{@const place = data.place}
	<main class="paper-screen font-serif">
		<div class="paper-card">
			<header class="border-b-4 border-double border-(--pp-ink) pb-4">
				<p class="font-ui text-[11px] font-semibold tracking-[0.18em] text-(--pp-ink-3) uppercase">
					Setting up {data.paper.name} · Step {place.number} of {place.total}
				</p>
				<nav aria-label="Setup steps" class="mt-3">
					<ol class="flex flex-wrap gap-x-6 gap-y-1">
						{#each STEPS as step, index (step.key)}
							<li>
								<a
									href={stepPath(step.key)}
									aria-current={step.key === place.key ? 'step' : undefined}
									class={step.key === place.key
										? 'font-bold text-(--pp-ink) no-underline'
										: 'text-(--pp-ink-3) no-underline hover:underline'}
								>
									{index + 1}. {step.label}
								</a>
							</li>
						{/each}
					</ol>
				</nav>
			</header>

			<div class="mx-auto mt-8 max-w-3xl">
				{#if data.step === 'sources'}
					<SourcesStep
						catalog={data.catalog}
						sources={data.sources}
						plugins={data.plugins}
						providers={data.providers}
						connections={data.connections}
						notice={data.notice}
						{form}
						setupPlugin={data.setupPlugin}
						setupLink={data.setupLink}
						returnTo={stepPath('sources')}
					/>
				{:else if data.step === 'delivery'}
					<DeliveryStep
						paperId={data.paper.id}
						schedule={data.schedule}
						message={form && form.action === 'saveDelivery' ? form.message : null}
					/>
				{:else}
					<ReviewStep sources={data.sources} schedule={data.schedule} />
				{/if}

				{#if form && form.action === 'createPaper'}
					<p class="mt-6 text-sm text-(--pp-red)" role="alert">{form.message}</p>
				{/if}

				<footer class="mt-10 flex flex-wrap items-center justify-between gap-4 border-t border-(--pp-edge) pt-6">
					<div>
						{#if place.back}
							<a class={linkClass} href={stepPath(place.back)}>← Back</a>
						{/if}
					</div>
					<div class="flex flex-wrap items-center gap-5">
						{#if place.key !== 'review'}
							<form method="POST" action={`?step=${place.key}&/createPaper`}>
								<button class={`${linkClass} cursor-pointer text-sm`}>
									Skip setup and make my paper
								</button>
							</form>
						{/if}
						{#if place.key === 'sources'}
							<a class={`${buttonClass} w-auto! px-8 no-underline`} href={stepPath('delivery')}>
								Continue
							</a>
						{:else if place.key === 'delivery'}
							<button form="delivery-form" class={`${buttonClass} w-auto! px-8`}>Continue</button>
						{:else}
							<form method="POST" action={`?step=${place.key}&/createPaper`}>
								<button class={`${buttonClass} w-auto! px-8`}>Make my paper</button>
							</form>
						{/if}
					</div>
				</footer>
			</div>
		</div>
	</main>
{/if}
