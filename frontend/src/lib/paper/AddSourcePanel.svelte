<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount } from 'svelte';
	import ConnectedAccountCard from './ConnectedAccountCard.svelte';
	import {
		asSourceResult,
		detectSource,
		feedHost,
		isAdded,
		seedTagFor,
		setupPlugins,
		type ActionResultLike
	} from './sources';
	import { withQuery } from './returnTo';
	import type { Connection, PluginOut, ProviderStatus, Source, StarterSource } from './types';

	/**
	 * The "Add a source" panel: paste a link, then the platforms (Substack, one per
	 * loaded plugin, Spotify), each opening its own cards. The Sources page shows it
	 * inside its "Add a source" button; setup shows the same panel inside "Other
	 * sources" (issue 109), so the two cannot drift apart.
	 *
	 * The page that mounts it must have the `addSource`, `setupSource` and the
	 * connection actions. `returnTo` (setup) sends every action, every plugin's
	 * setup card and the Spotify sign-in back to that page; without it they behave
	 * as on the Sources page.
	 */
	let {
		sources,
		catalog,
		plugins = [],
		providers,
		connections,
		notice = null,
		form,
		actionPath = '',
		returnTo
	}: {
		sources: Source[];
		catalog: StarterSource[];
		/** The loaded plugins: each gets its own platform and setup card. */
		plugins?: PluginOut[];
		/** Which outside accounts the instance has set up. Omit where they were not loaded. */
		providers?: ProviderStatus[] | null;
		/** This user's connected accounts. Omit where they were not loaded. */
		connections?: Connection[] | null;
		/** What to say after a return from a provider's sign-in. */
		notice?: { kind: 'connected' | 'error'; message: string } | null;
		form?: ActionResultLike | null;
		/** The route that owns the actions: '' for the current page, '/sources' from another. */
		actionPath?: string;
		/** The page every action comes back to (setup); default the Sources page's own behaviour. */
		returnTo?: string;
	} = $props();

	let mounted = $state(false);
	onMount(() => {
		mounted = true;
	});

	let adding = $state(false);
	/** The catalog card being added. */
	let addingCard = $state<string | null>(null);
	let browseQuery = $state('');
	let onlyAdded = $state(false);
	/** Which platform's sources the add panel is showing; null is the list of platforms. */
	// A return from a sign-in opens on that platform, so the notice is next to its card.
	// svelte-ignore state_referenced_locally
	let platform = $state<string | null>(notice ? 'spotify' : null);
	/**
	 * The card copy for a plugin the catalog offers. A plugin with no entry
	 * still gets a platform and a card, named from its manifest: the panel must
	 * not need a frontend change to show a new plugin (docs/plugins.md §3).
	 */
	const CARD_COPY: Record<string, { label: string; genre: string; host: string; blurb: string }> = {
		all_events: {
			label: 'Local events',
			genre: 'Local events',
			host: 'allevents.in',
			blurb:
				'What is on in a city, from allevents.in. Pick the city when you add it — a pasted link or just the city name.'
		},
		anilist: {
			label: 'AniList',
			genre: 'Anime & manga',
			host: 'anilist.co',
			blurb:
				'New and upcoming episodes of the shows you are watching, and what is trending in anime and manga. Add your public AniList profile.'
		},
		youtube: {
			label: 'YouTube',
			genre: 'Video',
			host: 'youtube.com',
			blurb:
				'New videos from a channel or playlist. Works with no setup; an optional API key adds length, comments, tags and more.'
		},
		google_news: {
			label: 'Google News',
			genre: 'News',
			host: 'news.google.com',
			blurb:
				'Headlines from Google News for a topic, like Technology, or for anything you search for, with the outlets that covered each story.'
		},
		web_recipe: {
			label: 'Web recipe',
			genre: 'Any page',
			host: 'Your recipe box',
			blurb:
				'Follow a page that has no feed. Use a saved recipe, or write one that points at the list and the fields inside each story.'
		},
		spotify: {
			label: 'Spotify',
			genre: 'Music & podcasts',
			host: 'spotify.com',
			blurb:
				'New releases from the artists you follow and new episodes of the podcasts you have saved. Connect your Spotify account to add it.'
		}
	};
	const copyFor = (plugin: PluginOut) =>
		CARD_COPY[plugin.id] ?? {
			label: plugin.name,
			genre: 'Source',
			host: plugin.id.replace(/_/g, '.'),
			blurb: `Add this source and set its options.`
		};

	/** Platforms people ask for. A plugin adds its own; these have none yet. */
	const WANTED = [{ key: 'spotify', label: 'Spotify' }];
	/** The ones still without a loaded plugin (Spotify leaves once its plugin is loaded). */
	const SOON = $derived(
		WANTED.filter((option) => !configurable.some((plugin) => plugin.id === option.key))
	);

	/** Loaded plugins without a platform of their own (not `substack`). */
	const configurable = $derived(setupPlugins(plugins));

	/** One platform per loaded plugin, then the ones still to come. */
	const platforms = $derived([
		{ key: 'substack', label: 'Substack' },
		...configurable.map((plugin) => ({ key: plugin.id, label: copyFor(plugin).label })),
		...SOON
	]);
	const ready = $derived(new Set(['substack', ...configurable.map((plugin) => plugin.id)]));
	const platformLabel = $derived(
		platforms.find((option) => option.key === platform)?.label ?? 'Sources'
	);
	/**
	 * Which platform's card list to draw. Without JavaScript there is no
	 * platform chooser, so the page falls back to the starter catalog — the
	 * no-JS path that always worked. The setup card itself renders
	 * server-side from `?setup=<plugin>`, so a plugin source is still addable
	 * without JS.
	 */
	const shown = $derived(platform ?? 'substack');

	const result = $derived(asSourceResult(form));

	/**
	 * What a blank tag field will do, so the reader sees the default before
	 * saving: the platform's tag for what they typed so far.
	 */
	const tagHint = $derived.by(() => {
		const found = detectSource(draft);
		return 'error' in found ? 'feed' : seedTagFor(found.kind);
	});
	const addError = $derived(
		result?.action === 'addSource' && 'message' in result ? result : null
	);

	// The draft is component state, not a re-applied value attribute: opening or
	// closing the settings popup re-runs the load and re-renders this view, and
	// the reader's unsaved text has to survive that. It starts from a rejected
	// entry the server sent back, so a page without JavaScript keeps it too.
	// svelte-ignore state_referenced_locally
	let draft = $state(addError?.source ?? '');
	/** The tags typed with the link; blank keeps the platform's own tag. */
	let tagsDraft = $state('');
	// Later rejections restore the field.
	$effect(() => {
		if (addError?.source) draft = addError.source;
	});

	const cards = $derived(
		catalog.filter((entry) => {
			const q = browseQuery.trim().toLowerCase();
			const text = `${entry.name} ${entry.genre} ${entry.description}`.toLowerCase();
			return (!q || text.includes(q)) && (!onlyAdded || isAdded(entry, sources));
		})
	);
	/** Where a plugin's Add opens its setup card: this page in setup, else the Sources page. */
	const setupHref = (id: string) =>
		returnTo ? withQuery(returnTo, { setup: id }) : `${actionPath || '/sources'}?setup=${id}`;
</script>

<div class="panel">
	<form
		method="POST"
		action={`${actionPath}?/addSource`}
		class="link"
		use:enhance={() => {
			adding = true;
			return async ({ result, update }) => {
				// Clears the field after an add; an error keeps what was typed.
				await update();
				if (result.type === 'success') {
					draft = '';
					tagsDraft = '';
				}
				adding = false;
			};
		}}
	>
		{#if returnTo}<input type="hidden" name="return_to" value={returnTo} />{/if}
		<label for="sm-link" class="lbl">Paste a link</label>
		<div class="link-row">
			<input
				id="sm-link"
				name="source"
				required
				maxlength="2048"
				autocomplete="off"
				autocapitalize="none"
				placeholder="A Substack handle, or a link to a feed"
				aria-invalid={addError !== null}
				aria-describedby={addError ? 'sm-link-error' : undefined}
				bind:value={draft}
			/>
			<button class="btn" disabled={adding}>{adding ? 'Checking…' : 'Add'}</button>
		</div>
		<div class="tags-row">
			<label for="sm-tags" class="lbl">Tags</label>
			<input
				id="sm-tags"
				name="tags"
				autocomplete="off"
				autocapitalize="none"
				placeholder={tagHint}
				aria-describedby="sm-tags-hint"
				bind:value={tagsDraft}
			/>
		</div>
		<p id="sm-tags-hint" class="hint">Comma separated. Blank uses {tagHint}.</p>
		{#if addError}
			<p id="sm-link-error" role="alert" class="err">{addError.message}</p>
		{/if}
	</form>

	<div class="browse">
		{#if mounted && platform === null}
			<ul class="platforms">
				{#each platforms as option (option.key)}
					<li>
						{#if ready.has(option.key)}
							<button type="button" class="platform" onclick={() => (platform = option.key)}>
								<span class="p-name">{option.label}</span>
							</button>
						{:else}
							<span class="platform soon" aria-disabled="true">
								<span class="p-name">{option.label}</span>
								<span class="p-note">Coming soon</span>
							</span>
						{/if}
					</li>
				{/each}
			</ul>
		{:else}
			{#if mounted}
				<div class="browse-head">
					<button type="button" class="back" onclick={() => (platform = null)}>
						All platforms
					</button>
					<h3>{platformLabel}</h3>
				</div>
			{/if}
			{#if shown === 'substack'}
				<div class="browse-bar">
					{#if mounted}
						<input
							type="search"
							class="search"
							placeholder="Search sources"
							aria-label="Search sources"
							autocomplete="off"
							bind:value={browseQuery}
						/>
						<label class="toggle">
							<input type="checkbox" bind:checked={onlyAdded} />
							Show added only
						</label>
					{/if}
					<p class="browse-count" aria-live="polite">
						Showing {cards.length}
						{cards.length === 1 ? 'source' : 'sources'}
					</p>
				</div>
				<ul class="cards">
					{#each cards as entry (entry.alias)}
						{@const have = isAdded(entry, sources)}
						<li class="card">
							<form
								method="POST"
								action={`${actionPath}?/addSource`}
								use:enhance={() => {
									addingCard = entry.name;
									return async ({ update }) => {
										await update({ reset: false });
										addingCard = null;
									};
								}}
							>
								<input type="hidden" name="source" value={entry.name} />
								{#if returnTo}<input type="hidden" name="return_to" value={returnTo} />{/if}
								<div class="card-top">
									<strong class="card-name">{entry.name}</strong>
									{#if have}<span class="badge">Added</span>{/if}
								</div>
								<span class="genre">{entry.genre}</span>
								<span class="host" title={feedHost(entry.feed_url)}>{feedHost(entry.feed_url)}</span>
								<p class="desc">{entry.description}</p>
								<button class="card-add" disabled={have || addingCard === entry.name}>
									{have ? 'Added' : addingCard === entry.name ? 'Adding…' : 'Add'}
								</button>
							</form>
						</li>
					{:else}
						<li class="none">No sources match.</li>
					{/each}
				</ul>
			{:else}
				{#each configurable.filter((plugin) => plugin.id === shown) as plugin (plugin.id)}
					{@const copy = copyFor(plugin)}
					{#if plugin.auth_provider}
						<ConnectedAccountCard
							plugin={{ ...plugin, auth_provider: plugin.auth_provider }}
							genre={copy.genre}
							blurb={copy.blurb}
							{providers}
							{connections}
							{notice}
							{form}
							{actionPath}
							{returnTo}
						/>
					{:else}
					<ul class="cards">
						<li class="card">
							<div class="card-top">
								<strong class="card-name">{plugin.name}</strong>
							</div>
							<span class="genre">{copy.genre}</span>
							<span class="host" title={copy.host}>{copy.host}</span>
							<p class="desc">{copy.blurb}</p>
							{#if plugin.id === 'web_recipe'}
								<a class="card-add" href="/recipes">Recipe box</a>
								<a class="card-link" href={setupHref(plugin.id)} rel="nofollow">
									Set up manually
								</a>
							{:else}
								<a
									class="card-add"
									href={setupHref(plugin.id)}
									rel="nofollow"
								>
									Add
								</a>
							{/if}
						</li>
					</ul>
					{/if}
				{/each}
			{/if}
		{/if}
	</div>
</div>

<style>
	/* The source manager's colours, set here too so the panel looks the same on setup. */
	.panel {
		--sm-ink: #2a1a10;
		--sm-soft: #5c4a3d;
		--sm-muted: #6b5848;
		--sm-line: #d9cdb9;
		--sm-sheet: #fbf9f4;
		--sm-brown: #3f2417;
		--sm-red: #a4472d;
		--sm-tea: #8e5f2e;
		color: var(--sm-ink);
	}
	.lbl,
	.genre,
	.badge,
	.browse-count,
	.toggle {
		font-family: 'Inter', system-ui, sans-serif;
	}

	/* ---- buttons ---- */
	.btn {
		display: inline-block;
		cursor: pointer;
		border: 0;
		border-radius: 6px;
		background: var(--sm-brown);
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
		background: var(--sm-tea);
	}
	.btn:disabled {
		opacity: 0.55;
		cursor: default;
	}

	/* ---- add panel ---- */
	.panel {
		margin-top: 12px;
		padding: 18px 20px 20px;
		background: var(--sm-sheet);
		border: 1px solid var(--sm-line);
		border-radius: 10px;
		box-shadow: 0 14px 24px -16px #3f241780;
	}
	.lbl {
		display: block;
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.16em;
		text-transform: uppercase;
		color: var(--sm-soft);
	}
	.link-row {
		display: flex;
		gap: 12px;
		align-items: flex-end;
		margin-top: 6px;
	}
	.link-row input,
	.search {
		width: 100%;
		min-width: 0;
		box-sizing: border-box;
		border: 0;
		border-bottom: 1.5px solid var(--sm-soft);
		background: transparent;
		padding: 8px 0;
		font: 16px 'Source Serif 4', Georgia, serif;
		color: var(--sm-ink);
	}
	.link-row input::placeholder,
	.search::placeholder {
		color: var(--sm-muted);
		font-style: italic;
	}
	.link-row input:focus,
	.search:focus {
		outline: none;
		/* A shadow thickens the line; a wider border would resize the field on focus. */
		border-bottom-color: var(--sm-tea);
		box-shadow: 0 1px 0 var(--sm-tea);
	}
	.link-row input[aria-invalid='true'] {
		border-bottom-color: var(--sm-red);
	}
	.tags-row {
		margin-top: 14px;
	}
	.tags-row input {
		width: 100%;
		min-width: 0;
		box-sizing: border-box;
		margin-top: 6px;
		border: 0;
		border-bottom: 1.5px solid var(--sm-soft);
		background: transparent;
		padding: 6px 0;
		font: 14px 'Source Serif 4', Georgia, serif;
		color: var(--sm-ink);
	}
	.tags-row input::placeholder {
		color: var(--sm-muted);
		font-style: italic;
	}
	.tags-row input:focus {
		outline: none;
		border-bottom-color: var(--sm-tea);
		box-shadow: 0 1px 0 var(--sm-tea);
	}
	.hint {
		margin: 6px 0 0;
		font-size: 12px;
		color: var(--sm-muted);
	}
	.err {
		margin: 8px 0 0;
		font-size: 14px;
		font-weight: 700;
		color: var(--sm-red);
	}

	.browse {
		margin-top: 18px;
		padding-top: 14px;
		border-top: 1px solid var(--sm-line);
	}
	.platforms {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
		gap: 10px;
		margin: 0;
		padding: 0;
		list-style: none;
	}
	.platform {
		display: flex;
		flex-direction: column;
		gap: 6px;
		width: 100%;
		box-sizing: border-box;
		min-height: 84px;
		padding: 14px;
		text-align: left;
		cursor: pointer;
		/* Warm paper with a little grain (the desk's, lighter), not flat white. */
		background: #fdfaf2 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3CfeColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.05 0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E");
		border: 1px solid var(--sm-line);
		border-radius: 10px;
		color: inherit;
		font: inherit;
		transition:
			translate 0.2s,
			box-shadow 0.2s,
			border-color 0.2s;
	}
	.platform:hover:not(.soon) {
		translate: 0 -2px;
		border-color: var(--sm-tea);
		box-shadow: 0 10px 18px -12px #3f241790;
	}
	.platform.soon {
		cursor: default;
		background: transparent;
		border-style: dashed;
		color: var(--sm-muted);
	}
	.p-name {
		font: 700 18px/1.1 'Playfair Display', Georgia, serif;
	}
	.p-note {
		font: 600 10px 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--sm-muted);
	}
	.browse-head {
		display: flex;
		align-items: baseline;
		gap: 14px;
		margin-bottom: 8px;
	}
	.browse-head h3 {
		margin: 0;
		font: 700 20px/1.1 'Playfair Display', Georgia, serif;
	}
	.back {
		cursor: pointer;
		border: 0;
		background: none;
		padding: 0;
		font: 600 14px 'Source Serif 4', Georgia, serif;
		color: var(--sm-brown);
		text-decoration: underline;
		text-decoration-color: var(--sm-tea);
		text-underline-offset: 4px;
	}
	.browse-bar {
		display: flex;
		flex-wrap: wrap;
		gap: 10px 18px;
		align-items: flex-end;
	}
	.browse-bar .search {
		flex: 1;
		min-width: 160px;
	}
	.toggle {
		display: flex;
		gap: 7px;
		align-items: center;
		padding-bottom: 6px;
		font-size: 11px;
		font-weight: 600;
		letter-spacing: 0.08em;
		text-transform: uppercase;
		color: var(--sm-soft);
		cursor: pointer;
	}
	.toggle input {
		width: 15px;
		height: 15px;
		accent-color: var(--sm-brown);
	}
	.browse-count {
		margin: 0 0 0 auto;
		padding-bottom: 6px;
		font-size: 12px;
		color: var(--sm-soft);
	}
	.cards {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(168px, 1fr));
		gap: 10px;
		margin: 10px 0 0;
		padding: 0;
		list-style: none;
	}
	.card form {
		position: relative;
		display: flex;
		flex-direction: column;
		height: 100%;
		min-height: 150px;
		box-sizing: border-box;
		padding: 11px 12px 12px;
		/* Warm paper with a little grain (the desk's, lighter), not flat white. */
		background: #fdfaf2 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3CfeColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.05 0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E");
		border: 1px solid var(--sm-line);
		border-radius: 8px;
		transition:
			translate 0.2s,
			box-shadow 0.2s,
			border-color 0.2s;
	}
	.card form:hover,
	.card form:focus-within {
		translate: 0 -2px;
		border-color: var(--sm-tea);
		box-shadow: 0 10px 18px -12px #3f241790;
	}
	.card-top {
		display: flex;
		gap: 8px;
		align-items: flex-start;
		justify-content: space-between;
	}
	.card-name {
		font-size: 15px;
		line-height: 1.25;
		overflow-wrap: anywhere;
	}
	.badge {
		flex: none;
		border-radius: 3px;
		background: var(--sm-brown);
		color: #f6f2ea;
		padding: 2px 5px;
		font-size: 8.5px;
		font-weight: 700;
		letter-spacing: 0.1em;
		text-transform: uppercase;
	}
	.genre {
		margin-top: 3px;
		font-size: 9.5px;
		font-weight: 600;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--sm-tea);
	}
	.host {
		font-size: 12px;
		color: var(--sm-soft);
		overflow-wrap: anywhere;
	}
	.card .host {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		overflow-wrap: normal;
	}
	.desc {
		margin: 6px 0 10px;
		font-size: 13px;
		line-height: 1.35;
		display: -webkit-box;
		-webkit-line-clamp: 3;
		line-clamp: 3;
		-webkit-box-orient: vertical;
		overflow: hidden;
	}
	.card-add {
		margin-top: auto;
		align-self: flex-start;
		cursor: pointer;
		border: 1.5px solid var(--sm-brown);
		border-radius: 5px;
		background: transparent;
		color: var(--sm-brown);
		padding: 7px 12px;
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		transition:
			background-color 0.2s,
			color 0.2s;
	}
	.card-add:hover:not(:disabled) {
		background: var(--sm-brown);
		color: #f6f2ea;
	}
	.card-add:disabled {
		opacity: 0.55;
		cursor: default;
	}
	.card-link {
		margin-top: 8px;
		align-self: flex-start;
		color: var(--sm-soft);
		font: 600 10px/1.3 'Inter', system-ui, sans-serif;
		letter-spacing: 0.08em;
		text-underline-offset: 3px;
		text-transform: uppercase;
	}
	.none {
		padding: 14px 0;
		color: var(--sm-soft);
		list-style: none;
	}

	/* ---- containers ---- */
	/* A source's tags, under its name: what a section matches. */

	/* ---- narrow screens: the row stacks, nothing scrolls sideways ---- */
	@media (max-width: 640px) {
		.link-row {
			flex-direction: column;
			align-items: stretch;
		}
	}

	/* ---- a gentle entrance, and no motion for those who ask for none ---- */
	@keyframes sm-rise {
		from {
			opacity: 0;
			translate: 0 8px;
		}
	}
	@media (prefers-reduced-motion: no-preference) {
		.card {
			animation: sm-rise 0.4s ease both;
		}
		.card:nth-child(2) {
			animation-delay: 40ms;
		}
		.card:nth-child(3) {
			animation-delay: 80ms;
		}
		.card:nth-child(4) {
			animation-delay: 120ms;
		}
		.card:nth-child(5) {
			animation-delay: 160ms;
		}
		.card:nth-child(n + 6) {
			animation-delay: 200ms;
		}
	}
</style>
