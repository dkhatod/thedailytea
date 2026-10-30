<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, inputClass, labelClass, linkClass } from '#lib';
	import { readerPath, settingsPath } from '../../lib/paper/routes';
	import SourceManager from '../../lib/paper/SourceManager.svelte';
	import type { PageProps } from './$types';

	let { data, form }: PageProps = $props();
	let leaving = $state(false);

	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	const jobFailed = $derived(data.job?.status === 'failed' || data.job?.status === 'dead');
	const generateError = $derived(form?.action === 'generate' && 'message' in form ? form : null);
	const latestHref = $derived(
		data.paper && data.latest ? readerPath(data.paper.id, data.latest.number) : null
	);

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
</script>

<svelte:head>
	<title>Your paper · The Daily Tea</title>
	{#if working}
		<!-- Poll the generate job without JavaScript: reload until it finishes. -->
		<meta http-equiv="refresh" content="2" />
	{/if}
</svelte:head>

<main class="paper-screen font-serif">
<div class="paper-card">
	<header class="border-b-4 border-double border-(--pp-ink) pb-5 text-center">
		<p class={labelClass}>The Daily Tea</p>
		<h1 class="mt-2 font-display text-4xl font-black tracking-tight">
			{data.paper?.name ?? 'Your paper'}
		</h1>
	</header>

	{#if data.paper}
		<p class="mt-3 text-right text-sm">
			<a href={settingsPath(data.paper.id)} class={linkClass}>Schedule and settings</a>
		</p>
	{/if}

	{#if data.error}
		<p role="alert" class="mt-8 rounded-md border border-(--pp-red) p-3 text-(--pp-red)">
			{data.error}
		</p>
	{:else}
		<section aria-labelledby="controls" class="mt-6">
			<h2 id="controls" class="sr-only">Paper controls</h2>

			<form method="POST" action="?/generate" class="flex flex-col justify-end gap-2">
				<p class={labelClass}>Generate now</p>
				<button disabled={working} class={buttonClass}>
					{working ? 'Composing your paper…' : 'Generate my paper'}
				</button>
				{#if working}
					<p role="status" class="text-sm text-(--pp-ink-2)">
						Fetching your sources and composing. This page updates by itself.
					</p>
				{:else if jobFailed}
					<p role="alert" class="text-sm text-(--pp-red)">
						Your paper could not be composed. Try again.
					</p>
				{:else if generateError}
					<p role="alert" class="text-sm text-(--pp-red)">{generateError.message}</p>
				{/if}
			</form>
		</section>

		<SourceManager sources={data.sources} catalog={data.catalog} {form} />

		<section aria-labelledby="latest" class="mt-8">
			<h2 id="latest" class="border-b border-(--pp-edge-2) pb-2 font-display text-2xl font-bold">
				Latest edition
			</h2>
			{#if data.latest}
				<p class="mt-2 text-sm">
					{#if latestHref}
						<a class={linkClass} href={latestHref}>No. {data.latest.number}</a>
					{:else}
						No. {data.latest.number}
					{/if}
					{#if data.latest.composed_at}
						· composed {timeFormat.format(new Date(data.latest.composed_at))}
					{/if}
					{#if data.latest.item_count !== undefined}
						· {data.latest.item_count} item{data.latest.item_count === 1 ? '' : 's'}
					{/if}
				</p>
				{#if latestHref}
					<a class={`${linkClass} mt-1 inline-block text-sm`} href={latestHref}>
						Read it
					</a>
				{/if}

			{:else if !working}
				<p class="mt-2 text-sm text-(--pp-ink-3)">No editions yet. Generate your paper.</p>
			{/if}
		</section>
	{/if}

	<form
		method="POST"
		action="?/logout"
		class="mt-12 border-t border-(--pp-edge) pt-4 text-center"
		use:enhance={() => {
			leaving = true;
			return async ({ update }) => {
				await update();
				leaving = false;
			};
		}}
	>
		<button disabled={leaving} class={`${linkClass} text-sm`}>Log out</button>
	</form>
</div>
</main>
