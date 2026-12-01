<script lang="ts">
	import { enhance } from '$app/forms';
	import { inputClass, labelClass, linkClass } from '#lib';
	import ConnectedAccountCard from '../paper/ConnectedAccountCard.svelte';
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
	 * The six starters are shown as cards that say what each one is, with Keep
	 * or Remove. Below them, adding your own: a pasted link, a platform's own
	 * setup card, and Connect Spotify. None of the source manager's tools (status,
	 * Fetch now, settings) appear here; they are on the Sources page afterwards.
	 * Every control is a plain form posting to this page, so it works without
	 * JavaScript, and every one comes back to this step.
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

	/** Platforms you can add from here, in a plain sentence, when their plugin is loaded. */
	const PLATFORMS: Record<string, string> = {
		youtube: 'a YouTube channel',
		google_news: 'a Google News topic',
		all_events: 'events in your city',
		anilist: 'your AniList list'
	};

	const result = $derived(asSourceResult(form));
	const addError = $derived(
		result?.action === 'addSource' && 'message' in result ? result.message : null
	);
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
	const addable = $derived(plugins.filter((plugin) => plugin.id in PLATFORMS));
	const connectable = $derived(plugins.filter((plugin) => Boolean(plugin.auth_provider)));
	const setupHref = (id: string) =>
		`${returnTo}${returnTo.includes('?') ? '&' : '?'}setup=${encodeURIComponent(id)}`;

	const WORDS = ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'];
	const starterCount = $derived(WORDS[catalog.length] ?? String(catalog.length));

	let draft = $state('');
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
		ones you like, remove the rest, and add your own below.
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

<section class="mt-10" aria-labelledby="own-title">
	<h3 id="own-title" class="font-display text-2xl font-bold">Add your own</h3>

	{#if setupPlugin}
		<div class="mt-4">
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

	<form method="POST" action="?step=sources&/addSource" class="mt-4" use:enhance={enhanced('link')}>
		<input type="hidden" name="return_to" value={returnTo} />
		<label for="own-link" class={labelClass}>Paste a link</label>
		<div class="mt-1 flex items-end gap-3">
			<input
				id="own-link"
				name="source"
				class={inputClass}
				required
				maxlength="2048"
				autocomplete="off"
				autocapitalize="none"
				placeholder="A newsletter, a blog's feed, a YouTube channel…"
				aria-invalid={addError !== null}
				aria-describedby="own-link-help{addError ? ' own-link-error' : ''}"
				bind:value={draft}
			/>
			<button class="toggle add shrink-0" disabled={busy === 'link'}>
				{busy === 'link' ? 'Checking…' : 'Add'}
			</button>
		</div>
		<p id="own-link-help" class="mt-1 text-xs text-(--pp-ink-3)">
			A Substack, a blog or site with a feed, a YouTube channel, a Google News topic, an AniList
			profile, or a city on allevents.in.
		</p>
		{#if addError}
			<p id="own-link-error" role="alert" class="mt-2 text-sm font-bold text-(--pp-red)">
				{addError}
			</p>
		{/if}
	</form>

	{#if addable.length > 0}
		<p class="mt-5 text-sm">
			Or add
			{#each addable as plugin, index (plugin.id)}
				<a class={linkClass} href={setupHref(plugin.id)} rel="nofollow">{PLATFORMS[plugin.id]}</a
				>{index < addable.length - 2 ? ', ' : index === addable.length - 2 ? ' or ' : '.'}
			{/each}
		</p>
	{/if}

	{#each connectable as plugin (plugin.id)}
		<div class="mt-5">
			<ConnectedAccountCard
				plugin={{ ...plugin, auth_provider: plugin.auth_provider ?? '' }}
				genre="Connect an account"
				blurb="New releases from the artists you follow and new episodes of the podcasts you've saved. Read-only; you can disconnect any time."
				{providers}
				{connections}
				{notice}
				{form}
				{returnTo}
			/>
		</div>
	{/each}
</section>

<style>
	.starter {
		border: 1px solid var(--pp-edge, #d9cdb9);
		border-radius: 8px;
		background: #fff;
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
