<script lang="ts">
	import { enhance } from '$app/forms';
	import { buttonClass, labelClass, linkClass } from '#lib';
	import SourceManager from '../../lib/paper/SourceManager.svelte';
	import { readerPath, settingsPath } from '../../lib/paper/routes';
	import type { PaperOverview } from '../../lib/paper/types';

	/**
	 * The paper overview: the content of the sources page. The route owns the head,
	 * the popup and the actions; this owns only what the reader sees.
	 */
	/** Every action on the sources route shares one `form`; this view only reads the
	 * add/generate ones, so it accepts the union structurally and narrows by field. */
	type ActionData = { action: string; message?: string; [key: string]: unknown } | null;

	let {
		data,
		form = null,
		onsettings,
		onsettingsdown,
		onsettinghover,
		onsettinghoverleave
	}: {
		data: PaperOverview;
		form?: ActionData;
		/** Omit to leave the Settings links as plain navigation. */
		onsettings?: (event: MouseEvent) => void;
		/** Opens on press. A later click from the same pointer is ignored. */
		onsettingsdown?: (event: PointerEvent) => void;
		onsettinghover?: (event: PointerEvent) => void;
		onsettinghoverleave?: (event: PointerEvent) => void;
	} = $props();

	let leaving = $state(false);

	const working = $derived(data.job?.status === 'pending' || data.job?.status === 'running');
	const jobFailed = $derived(data.job?.status === 'failed' || data.job?.status === 'dead');
	const generateError = $derived(form?.action === 'generate' && 'message' in form ? form : null);
	const latestHref = $derived(
		data.paper && data.latest ? readerPath(data.paper.id, data.latest.number) : null
	);

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
</script>

<main class="paper-screen font-serif">
<div class="paper-card">
	<header class="border-b-4 border-double border-(--pp-ink) pb-5 text-center">
		<h1 class="font-display text-4xl font-black tracking-tight">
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

			<form method="POST" action="/sources?/generate" class="flex flex-col justify-end gap-2">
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

		<SourceManager
			sources={data.sources}
			catalog={data.catalog}
			{form}
			actionPath="/sources"
			{onsettings}
			{onsettingsdown}
			{onsettinghover}
			{onsettinghoverleave}
		/>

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
		action="/sources?/logout"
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
