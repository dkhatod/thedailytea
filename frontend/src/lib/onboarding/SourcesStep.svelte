<script lang="ts">
	import { enhance } from '$app/forms';
	import { labelClass } from '#lib';
	import AddSourcePanel from '../paper/AddSourcePanel.svelte';
	import SourceSetupCard from '../settings/SourceSetupCard.svelte';
	import { asSourceResult, feedHost, isAdded, type ActionResultLike } from '../paper/sources';
	import type {
		Connection,
		PluginOut,
		ProviderStatus,
		Source,
		StarterSource
	} from '../paper/types';
	import type { FieldError } from '../settings/validate';

	/**
	 * Setup's first step (issue 109): what goes in the paper.
	 *
	 * The six starters are shown as cards that say what each one is, with Remove
	 * or Add back. Below them, "Other sources" opens the very panel the Sources
	 * page's "Add a source" opens (`AddSourcePanel`): paste a link, or pick a
	 * platform (Substack, YouTube, Google News, Local events, Spotify...) and its
	 * card. None of the source manager's tools (status, Fetch now, settings)
	 * appear here. Every action comes back to this step.
	 */
	let {
		catalog,
		sources,
		plugins,
		providers,
		connections,
		notice = null,
		form,
		setupPlugin = null,
		setupLink = '',
		returnTo
	}: {
		catalog: StarterSource[];
		sources: Source[];
		plugins: PluginOut[];
		providers: ProviderStatus[] | null;
		connections: Connection[] | null;
		notice?: { kind: 'connected' | 'error'; message: string } | null;
		form?: ActionResultLike | null;
		/** The plugin whose setup card is open (`?setup=`), if any. */
		setupPlugin?: PluginOut | null;
		setupLink?: string;
		/** This step's own address: where every action comes back to. */
		returnTo: string;
	} = $props();

	const result = $derived(asSourceResult(form));
	const addError = $derived(result?.action === 'addSource' && 'message' in result);
	const added = $derived(result?.action === 'addSource' && 'added' in result ? result : null);
	const removed = $derived(
		result?.action === 'removeSource' && 'removed' in result ? result.removed : null
	);
	const setupResult = $derived(
		form && form.action === 'setupSource'
			? (form as { message?: string; errors?: FieldError[] })
			: null
	);

	/** The followed source a starter card stands for, if it is still followed. */
	const followed = (entry: StarterSource) =>
		sources.find(
			(source) =>
				source.feed_url === entry.feed_url || source.name.toLowerCase() === entry.name.toLowerCase()
		);
	/** Sources the reader added themselves: shown with the starters, so the list is the paper. */
	const own = $derived(sources.filter((source) => !catalog.some((entry) => isAdded(entry, [source]))));
	/** "Other sources" starts open when there is something to show in it. */
	const otherOpen = $derived(Boolean(setupPlugin || notice || addError));

	const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
	const starterCount = $derived(WORDS[catalog.length] ?? String(catalog.length));

	let busy = $state<string | null>(null);
	const enhanced = (key: string) => () => {
		busy = key;
		return async ({ update }: { update: (options?: { reset?: boolean }) => Promise<void> }) => {
			await update({ reset: false });
			busy = null;
		};
	};
</script>

<section aria-labelledby="sources-title">
	<h2 id="sources-title" class="font-display text-3xl font-black tracking-tight">
		Pick what goes in your paper
	</h2>
	<p class="mt-2 leading-relaxed text-(--pp-ink-2)">
		Your paper is made only from sources you choose. We started you with {starterCount}; keep the
		ones you like, remove the rest, and find more under Other sources.
	</p>

	{#if added}
		<p role="status" class="mt-4 text-(--pp-ink-2)">
			{added.already ? 'Already in your paper:' : 'Added'} <strong>{added.added}</strong>.
		</p>
	{:else if removed}
		<p role="status" class="mt-4 text-(--pp-ink-2)">Removed <strong>{removed}</strong>.</p>
	{/if}

	<ul class="mt-6 grid gap-3 sm:grid-cols-2" aria-label="Starter sources">
		{#each catalog as entry (entry.alias)}
			{@const source = followed(entry)}
			<li class="starter" data-kept={source ? 'yes' : 'no'}>
				<div class="flex items-baseline justify-between gap-3">
					<strong class="text-lg">{entry.name}</strong>
					<span class={labelClass}>{entry.genre}</span>
				</div>
				<p class="mt-1 text-xs text-(--pp-ink-3)">
					Substack newsletter · {feedHost(entry.feed_url)}
				</p>
				<p class="mt-2 text-sm leading-snug">{entry.description}</p>
				{#if source}
					<form method="POST" action="?step=sources&/removeSource" class="mt-3" use:enhance={enhanced(entry.alias)}>
						<input type="hidden" name="id" value={source.id} />
						<input type="hidden" name="name" value={entry.name} />
						<button class="toggle" disabled={busy === entry.alias}>
							{busy === entry.alias ? 'Removing…' : 'Remove'}
							<span class="sr-only">{entry.name}</span>
						</button>
					</form>
				{:else}
					<form method="POST" action="?step=sources&/addSource" class="mt-3" use:enhance={enhanced(entry.alias)}>
						<input type="hidden" name="source" value={entry.name} />
						<input type="hidden" name="return_to" value={returnTo} />
						<button class="toggle add" disabled={busy === entry.alias}>
							{busy === entry.alias ? 'Adding…' : 'Add back'}
							<span class="sr-only">{entry.name}</span>
						</button>
					</form>
				{/if}
			</li>
		{/each}
		{#each own as source (source.id)}
			<li class="starter" data-kept="yes">
				<div class="flex items-baseline justify-between gap-3">
					<strong class="text-lg">{source.name}</strong>
					<span class={labelClass}>Added by you</span>
				</div>
				{#if feedHost(source.feed_url)}
					<p class="mt-1 text-xs text-(--pp-ink-3)">{feedHost(source.feed_url)}</p>
				{/if}
				<form method="POST" action="?step=sources&/removeSource" class="mt-3" use:enhance={enhanced(source.id)}>
					<input type="hidden" name="id" value={source.id} />
					<input type="hidden" name="name" value={source.name} />
					<button class="toggle" disabled={busy === source.id}>
						{busy === source.id ? 'Removing…' : 'Remove'}
						<span class="sr-only">{source.name}</span>
					</button>
				</form>
			</li>
		{/each}
	</ul>

	<p class="mt-4 text-sm text-(--pp-ink-2)" aria-live="polite">
		{#if sources.length === 0}
			Your paper has no sources yet. You can add them here or later, on your Sources page.
		{:else}
			Your paper has {sources.length} {sources.length === 1 ? 'source' : 'sources'}.
		{/if}
	</p>
</section>

<section class="mt-8" aria-label="Other sources">
	{#if setupPlugin}
		<div class="mb-6">
			<SourceSetupCard
				plugin={setupPlugin}
				link={setupLink}
				result={setupResult}
				action={`?step=sources&setup=${encodeURIComponent(setupPlugin.id)}&link=${encodeURIComponent(setupLink)}&/setupSource`}
				closeHref={returnTo}
				{returnTo}
			/>
		</div>
	{/if}
	<details class="add" open={otherOpen}>
		<summary class="btn">Other sources</summary>
		<AddSourcePanel
			{sources}
			{catalog}
			{plugins}
			{providers}
			{connections}
			{notice}
			{form}
			{returnTo}
		/>
	</details>
</section>

<style>
	/* The Sources page's "Add a source" button (SourceManager), so the two match. */
	.btn {
		display: inline-block;
		cursor: pointer;
		border: 0;
		border-radius: 6px;
		background: #3f2417;
		color: #f6f2ea;
		padding: 13px 18px;
		font: 600 11px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		transition: background-color 0.2s;
		list-style: none;
	}
	.btn::-webkit-details-marker {
		display: none;
	}
	.btn:hover {
		background: #8e5f2e;
	}
	.add > summary {
		width: fit-content;
	}
	.starter {
		border: 1px solid var(--pp-edge, #d9cdb9);
		border-radius: 8px;
		/* Warm paper with a little grain (the desk's, lighter), not flat white. */
		background: #fdfaf2 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3CfeColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.05 0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E");
		padding: 12px 14px 14px;
	}
	.starter[data-kept='no'] {
		background: transparent;
		border-style: dashed;
		opacity: 0.8;
	}
	.toggle {
		cursor: pointer;
		border: 1.5px solid var(--pp-coffee, #3f2417);
		border-radius: 5px;
		background: transparent;
		color: var(--pp-coffee, #3f2417);
		padding: 7px 12px;
		font:
			600 10px/1 'Inter',
			system-ui,
			sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
	}
	.toggle.add,
	.toggle:hover:not(:disabled) {
		background: var(--pp-coffee, #3f2417);
		color: var(--pp-paper, #f6f2ea);
	}
	.toggle:disabled {
		opacity: 0.55;
		cursor: default;
	}
</style>
