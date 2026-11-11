<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount } from 'svelte';
	import { SvelteMap } from 'svelte/reactivity';
	import { sourceSettingsPath } from './routes';
	import { cardState, providerName } from './connections';
	import {
		asSourceResult,
		detectSource,
		emptyNote,
		errorNote,
		feedHost,
		groupSources,
		isAdded,
		lastSuccessText,
		seedTagFor,
		setupPlugins,
		statusLabel,
		type ActionResultLike
	} from './sources';
	import type { Connection, PluginOut, ProviderStatus, Source, StarterSource } from './types';

	/**
	 * The paper's sources: a container per platform with the creators followed
	 * there, and an "Add a source" panel (paste a link, or pick a card from the
	 * starter catalog). Used by the sources page and by setup; the page that
	 * mounts it must have the `addSource`, `fetchNow` and `removeSource` actions
	 * (`lib/server/sourceActions.ts`). Everything works without JavaScript; the
	 * two search boxes and the "added only" filter appear once it has loaded.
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
		showHeading = true,
		onsettings,
		onsettingsdown,
		onsettinghover,
		onsettinghoverleave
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
		/** False when the page already titles the section; the heading stays for screen readers. */
		showHeading?: boolean;
		/** Omit to leave the Settings links as plain navigation. */
		onsettings?: (event: MouseEvent) => void;
		/** Opens on press. A later click from the same pointer is ignored. */
		onsettingsdown?: (event: PointerEvent) => void;
		onsettinghover?: (event: PointerEvent) => void;
		onsettinghoverleave?: (event: PointerEvent) => void;
	} = $props();

	let mounted = $state(false);
	onMount(() => {
		mounted = true;
	});

	let adding = $state(false);
	/** The catalog card being added. */
	let addingCard = $state<string | null>(null);
	/** The source whose "Fetch now" is waiting for the worker. */
	const pendingActions = new SvelteMap<string, 'fetching' | 'removing'>();
	let creatorQuery = $state('');
	let browseQuery = $state('');
	let onlyAdded = $state(false);
	/** The account whose Connect, Add or Disconnect is waiting on the server. */
	let acting = $state<string | null>(null);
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
	const addFail = $derived(
		result?.action === 'addSource' && 'message' in result ? result : null
	);
	const addError = $derived(addFail);
	const added = $derived(result?.action === 'addSource' && 'added' in result ? result : null);
	const removed = $derived(
		result?.action === 'removeSource' && 'removed' in result ? result : null
	);
	/** A fetch-now or remove message, shown under its own row. */
	const rowMessage = $derived(
		(result?.action === 'fetchNow' || result?.action === 'removeSource') && 'id' in result
			? result
			: null
	);

	// The draft is component state, not a re-applied value attribute: opening or
	// closing the settings popup re-runs the load and re-renders this view, and
	// the reader's unsaved text has to survive that. It starts from a rejected
	// entry the server sent back, so a page without JavaScript keeps it too.
	// svelte-ignore state_referenced_locally
	let draft = $state(addError?.source ?? '');
	/** The tags typed with the link; blank keeps the platform's own tag. */
	let tagsDraft = $state('');
	// svelte-ignore state_referenced_locally
	let addOpen = $state(addError !== null || notice !== null);
	// Later rejections restore the field and open the panel the same way.
	$effect(() => {
		if (addError?.source) draft = addError.source;
		if (addError) addOpen = true;
	});

	const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: 'long', timeStyle: 'short' });
	const fetchFormat = (d: Date) => timeFormat.format(d);

	const groups = $derived(
		groupSources(sources).map((group) => ({
			...group,
			shown: group.sources.filter((source) => {
				const q = creatorQuery.trim().toLowerCase();
				// A tag is how a reader finds a source again, so search covers it.
				const haystack = `${source.name} ${feedHost(source.feed_url)} ${(source.channels ?? []).join(' ')}`;
				return !q || haystack.toLowerCase().includes(q);
			})
		}))
	);
	const cards = $derived(
		catalog.filter((entry) => {
			const q = browseQuery.trim().toLowerCase();
			const text = `${entry.name} ${entry.genre} ${entry.description}`.toLowerCase();
			return (!q || text.includes(q)) && (!onlyAdded || isAdded(entry, sources));
		})
	);
</script>

<section class="sm" aria-labelledby="sources">
	<div class="sm-head" class:quiet={!showHeading}>
		<h2 id="sources" class:sr-only={!showHeading}>Sources</h2>
		<p class="sm-count">
			{sources.length}
			{sources.length === 1 ? 'source' : 'sources'}
		</p>
	</div>

	<details class="add" bind:open={addOpen}>
		<summary class="btn">Add a source</summary>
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
								{@const provider = plugin.auth_provider}
								{@const name = providerName(provider)}
								{@const state = cardState(provider, providers, connections)}
								<div class="acct" data-provider={provider}>
									<div class="card-top">
										<strong class="card-name">{plugin.name}</strong>
									</div>
									<span class="genre">{copy.genre}</span>
									<p class="desc">{copy.blurb}</p>
									{#if notice}
										<p
											role={notice.kind === 'error' ? 'alert' : 'status'}
											class={notice.kind === 'error' ? 'err' : 'status'}
										>
											{notice.message}
										</p>
									{/if}
									{#if form?.action === 'connectProvider' || form?.action === 'disconnectProvider' || form?.action === 'addConnected'}
										{#if 'message' in form && form.message}
											<p role="alert" class="err">{form.message}</p>
										{/if}
									{/if}
									{#if state.kind === 'elsewhere'}
										<p class="acct-note">
											Connect {name} from <a href="/sources">your Sources page</a>.
										</p>
									{:else if state.kind === 'not_set_up'}
										<p class="acct-note">
											{name} is not set up on this instance. Ask whoever runs it.
										</p>
									{:else if state.kind === 'connect'}
										<form
											method="POST"
											action={`${actionPath}?/connectProvider`}
											use:enhance={() => {
												acting = `connect:${provider}`;
												return async ({ update }) => {
													await update({ reset: false });
													acting = null;
												};
											}}
										>
											<input type="hidden" name="provider" value={provider} />
											<button class="card-add" disabled={acting === `connect:${provider}`}>
												{acting === `connect:${provider}` ? 'Opening…' : `Connect ${name}`}
											</button>
										</form>
										<p class="acct-note">
											You sign in on {name}'s own page. We keep a read-only link to your account,
											never your password.
										</p>
									{:else}
										<ul class="acct-list">
											{#each state.accounts as account (account.id)}
												<li class="acct-row" data-status={account.status}>
													{#if account.status === 'connected'}
														<p class="acct-who">
															Connected as <strong>{account.display_name}</strong>
														</p>
														<div class="acct-acts">
															<form
																method="POST"
																action={`${actionPath}?/addConnected`}
																use:enhance={() => {
																	acting = `add:${account.id}`;
																	return async ({ update }) => {
																		await update({ reset: false });
																		acting = null;
																	};
																}}
															>
																<input type="hidden" name="provider" value={provider} />
																<input type="hidden" name="connection_id" value={account.id} />
																<input type="hidden" name="display_name" value={account.display_name} />
																<button class="card-add" disabled={acting === `add:${account.id}`}>
																	{acting === `add:${account.id}` ? 'Adding…' : `Add ${name} source`}
																</button>
															</form>
															<form
																method="POST"
																action={`${actionPath}?/disconnectProvider`}
																use:enhance={() => {
																	acting = `disconnect:${account.id}`;
																	return async ({ update }) => {
																		await update({ reset: false });
																		acting = null;
																	};
																}}
															>
																<input type="hidden" name="connection_id" value={account.id} />
																<button
																	class="act"
																	disabled={acting === `disconnect:${account.id}`}
																>
																	{acting === `disconnect:${account.id}` ? 'Disconnecting…' : 'Disconnect'}
																</button>
															</form>
														</div>
													{:else}
														<p class="acct-who">
															<strong>{account.display_name}</strong> needs to be connected again.
															Your {name} sources keep their settings.
														</p>
														<form
															method="POST"
															action={`${actionPath}?/connectProvider`}
															use:enhance={() => {
																acting = `connect:${provider}`;
																return async ({ update }) => {
																	await update({ reset: false });
																	acting = null;
																};
															}}
														>
															<input type="hidden" name="provider" value={provider} />
															<button class="card-add" disabled={acting === `connect:${provider}`}>
																{acting === `connect:${provider}` ? 'Opening…' : `Reconnect ${name}`}
															</button>
														</form>
													{/if}
												</li>
											{/each}
										</ul>
									{/if}
								</div>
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
										<a class="card-link" href={`${actionPath || '/sources'}?setup=${plugin.id}`} rel="nofollow">
											Set up manually
										</a>
									{:else}
										<a
											class="card-add"
											href={`${actionPath || '/sources'}?setup=${plugin.id}`}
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
	</details>

	{#if added}
		<p role="status" class="status">
			{added.already ? 'Already following' : 'Following'}
			<strong>{added.added}</strong>. It is fetched before your next edition, or use Fetch now.
		</p>
	{:else if removed}
		<p role="status" class="status">
			Removed <strong>{removed.removed}</strong>. Its posts will not appear in your next edition.
		</p>
	{/if}

	{#if sources.length}
		{#if mounted}
			<input
				type="search"
				class="search creators-search"
				placeholder="Search your sources"
				aria-label="Search your sources"
				autocomplete="off"
				bind:value={creatorQuery}
			/>
		{/if}
		{#each groups as group (group.key)}
			<details class="container" open>
				<summary>
					<span class="c-name">{group.label}</span>
					<span class="c-count">
						{group.sources.length}
						{group.sources.length === 1 ? 'creator' : 'creators'}
					</span>
				</summary>
				<ul class="rows">
					{#each group.shown as source (source.id)}
						{@const note = errorNote(source)}
						{@const empty = emptyNote(source)}
						{@const message = rowMessage?.id === source.id ? rowMessage : null}
						<li class="row">
							<div class="who">
								<strong class="name">{source.name}</strong>
								<span class="host">{feedHost(source.feed_url)}</span>
								{#if source.channels?.length}
									<span class="tags">
										{#each source.channels as tag (tag)}<span class="tag-chip">{tag}</span>{/each}
									</span>
								{/if}
							</div>
							<span class="chip" data-health={source.health}>{statusLabel(source)}</span>
							<p class="when">
								<span class="lbl">Last successful fetch</span>
								{lastSuccessText(source.last_success_at, fetchFormat)}
							</p>
							<div class="acts">
								<form
									method="POST"
									action={`${actionPath}?/fetchNow`}
									use:enhance={({ cancel }) => {
										if (pendingActions.has(source.id)) return cancel();
										pendingActions.set(source.id, 'fetching');
										return async ({ update }) => {
											try {
												await update({ reset: false });
											} finally {
												pendingActions.delete(source.id);
											}
										};
									}}
								>
									<input type="hidden" name="id" value={source.id} />
									<button class="act" disabled={pendingActions.has(source.id)}>
										{pendingActions.get(source.id) === 'fetching' ? 'Fetching…' : 'Fetch now'}
									</button>
								</form>
								<!-- The settings-only prefetch owns this link; do not preload the whole route. -->
								<a
									class="gear"
									href={sourceSettingsPath(source.id)}
									data-sveltekit-preload-data="off"
									onclick={onsettings}
									onpointerdown={onsettingsdown}
									onpointerenter={onsettinghover}
									onpointerleave={onsettinghoverleave}
									aria-label={`Settings for ${source.alias}`}
									title="Settings"
								>
									<svg
										viewBox="0 0 24 24"
										class="gear-icon"
										fill="none"
										stroke="currentColor"
										stroke-width="2"
										stroke-linecap="round"
										stroke-linejoin="round"
										aria-hidden="true"
									>
										<path
											d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"
										/>
										<circle cx="12" cy="12" r="3" />
									</svg>
								</a>
								<details class="remove">
									<summary class="act">Remove</summary>
									<form
										method="POST"
										action={`${actionPath}?/removeSource`}
										class="remove-panel"
										use:enhance={({ cancel }) => {
											if (pendingActions.has(source.id)) return cancel();
											pendingActions.set(source.id, 'removing');
											return async ({ update }) => {
												try {
													await update({ reset: false });
												} finally {
													pendingActions.delete(source.id);
												}
											};
										}}
									>
										<input type="hidden" name="id" value={source.id} />
										<input type="hidden" name="name" value={source.name} />
										<p>
											Remove <strong>{source.name}</strong>? Its posts will not appear in your next
											edition. Editions you already have are not changed.
										</p>
										<button class="btn small" disabled={pendingActions.has(source.id)}>Remove</button>
									</form>
								</details>
							</div>
							{#if note || empty || (message && ('message' in message || !message.finished))}
								<div class="row-note">
									{#if message && 'message' in message}
										<p role="alert" class="err">{message.message}</p>
									{:else if message && 'finished' in message && !message.finished}
										<p role="status">
											Still fetching. This can take a minute; reload to see the result.
										</p>
									{/if}
									{#if empty}<p>{empty}</p>{/if}
									{#if note}
										<p>
											Last error{source.last_run_at
												? ` (${fetchFormat(new Date(source.last_run_at))})`
												: ''}: {note}
										</p>
									{/if}
								</div>
							{/if}
						</li>
					{:else}
						<li class="none">No sources match.</li>
					{/each}
				</ul>
			</details>
		{/each}
	{:else}
		<p class="empty">No sources yet. Add a source above.</p>
	{/if}
</section>

<style>
	.sm {
		--sm-ink: #2a1a10;
		--sm-soft: #5c4a3d;
		--sm-muted: #6b5848;
		--sm-line: #d9cdb9;
		--sm-sheet: #fbf9f4;
		--sm-brown: #3f2417;
		--sm-red: #a4472d;
		--sm-tea: #8e5f2e;
		margin-top: 2rem;
		color: var(--sm-ink);
	}
	.sm-head {
		display: flex;
		align-items: baseline;
		gap: 14px;
		padding-bottom: 8px;
		border-bottom: 1px solid var(--sm-line);
	}
	.sm h2 {
		margin: 0;
		font: 700 28px/1.1 'Playfair Display', Georgia, serif;
	}
	.sm-count,
	.lbl,
	.genre,
	.badge,
	.chip,
	.browse-count,
	.toggle {
		font-family: 'Inter', system-ui, sans-serif;
	}
	.sm-head.quiet {
		border-bottom: 0;
		padding-bottom: 0;
	}
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip-path: inset(50%);
		white-space: nowrap;
	}
	.sm-count {
		margin: 0;
		font-size: 12px;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--sm-muted);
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
	.btn.small {
		padding: 10px 14px;
		font-size: 10.5px;
	}

	/* ---- add panel ---- */
	.add {
		margin-top: 16px;
	}
	.add > summary {
		width: fit-content;
	}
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
		background: #fff;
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
		background: #fff;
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
	.none,
	.empty {
		padding: 14px 0;
		color: var(--sm-soft);
		list-style: none;
	}
	.status {
		margin: 14px 0 0;
		color: var(--sm-soft);
	}

	/* ---- containers ---- */
	.creators-search {
		display: block;
		margin: 18px 0 0;
		max-width: 28rem;
	}
	.container {
		margin-top: 18px;
		background: var(--sm-sheet);
		border: 1px solid var(--sm-line);
		border-radius: 12px;
		box-shadow: 0 16px 26px -20px #3f241780;
		transition: box-shadow 0.25s;
	}
	.container:hover {
		box-shadow: 0 20px 30px -20px #3f2417a0;
	}
	.container > summary {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
		padding: 16px 20px;
		cursor: pointer;
		list-style: none;
	}
	.container > summary::-webkit-details-marker {
		display: none;
	}
	.container > summary::after {
		content: '';
		order: 3;
		width: 8px;
		height: 8px;
		margin-left: 4px;
		border-right: 2px solid var(--sm-soft);
		border-bottom: 2px solid var(--sm-soft);
		rotate: 45deg;
		translate: 0 -2px;
		transition: rotate 0.2s;
	}
	.container[open] > summary::after {
		rotate: 225deg;
		translate: 0 2px;
	}
	/* A source's tags, under its name: what a section matches. */
	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-top: 3px;
	}
	.tag-chip {
		font-size: 10px;
		padding: 0 5px;
		border: 1px solid #d9cdb9;
		border-radius: 3px;
		color: #5a4a35;
	}
	.c-name {
		flex: 1;
		font: 700 21px/1.1 'Playfair Display', Georgia, serif;
	}
	.c-count {
		font: 600 11px 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		color: var(--sm-muted);
	}
	.rows {
		margin: 0;
		padding: 0 8px 8px;
		list-style: none;
		border-top: 1px solid var(--sm-line);
	}
	.row {
		position: relative;
		display: grid;
		grid-template-columns: minmax(0, 1.6fr) auto minmax(0, 1.2fr) auto;
		gap: 4px 16px;
		align-items: center;
		padding: 12px 12px;
		border-bottom: 1px solid #d9cdb966;
		border-radius: 6px;
		transition: background-color 0.2s;
	}
	.row:last-child {
		border-bottom: 0;
	}
	.row:hover {
		background: #fff8;
	}
	.who {
		display: flex;
		flex-direction: column;
		min-width: 0;
	}
	.name {
		font-size: 16px;
	}
	.chip {
		justify-self: start;
		border: 1px solid var(--sm-soft);
		border-radius: 3px;
		padding: 2px 7px;
		font-size: 10px;
		font-weight: 600;
		letter-spacing: 0.1em;
		text-transform: uppercase;
		white-space: nowrap;
		color: var(--sm-ink);
	}
	.chip[data-health='degraded'] {
		border-color: #9a6a1a;
		color: #7a5210;
	}
	.chip[data-health='failed'] {
		border-color: var(--sm-red);
		color: var(--sm-red);
	}
	.chip[data-health='unknown'] {
		border-style: dashed;
		color: var(--sm-muted);
	}
	.when {
		margin: 0;
		font-size: 14px;
	}
	.when .lbl {
		display: none;
	}
	.acts {
		display: flex;
		gap: 14px;
		align-items: center;
		justify-content: flex-end;
		white-space: nowrap;
	}
	.acts form {
		display: inline;
	}
	.act {
		cursor: pointer;
		border: 0;
		background: none;
		padding: 0;
		font: 600 14px 'Source Serif 4', Georgia, serif;
		color: var(--sm-brown);
		text-decoration: underline;
		text-decoration-color: var(--sm-tea);
		text-underline-offset: 4px;
		list-style: none;
	}
	.act::-webkit-details-marker {
		display: none;
	}
	.act:hover {
		color: var(--sm-tea);
	}
	.act:disabled {
		opacity: 0.6;
		cursor: default;
	}
	.gear {
		display: inline-grid;
		place-items: center;
		width: 28px;
		height: 28px;
		border-radius: 50%;
		color: var(--sm-soft);
		transition:
			color 0.2s,
			background-color 0.2s,
			rotate 0.4s;
	}
	.gear:hover {
		color: var(--sm-ink);
		background: #3f241714;
		rotate: 40deg;
	}
	.gear-icon {
		width: 17px;
		height: 17px;
	}
	.remove {
		display: inline;
	}
	.remove-panel {
		position: absolute;
		right: 12px;
		top: calc(100% - 4px);
		z-index: 6;
		width: min(19rem, calc(100% - 24px));
		box-sizing: border-box;
		padding: 14px;
		background: var(--sm-sheet);
		border: 1px solid var(--sm-soft);
		border-radius: 8px;
		box-shadow: 0 18px 28px -14px #3f2417b0;
		white-space: normal;
	}
	.remove-panel p {
		margin: 0 0 12px;
		font-size: 14px;
		line-height: 1.4;
	}
	.row-note {
		grid-column: 1 / -1;
		font-size: 14px;
		color: var(--sm-soft);
	}
	.row-note p {
		margin: 2px 0 0;
	}

	/* ---- narrow screens: the row stacks, nothing scrolls sideways ---- */
	@media (max-width: 640px) {
		.row {
			grid-template-columns: minmax(0, 1fr) auto;
		}
		.when {
			grid-column: 1 / -1;
		}
		.when .lbl {
			display: inline;
			margin-right: 6px;
		}
		.acts {
			grid-column: 1 / -1;
			justify-content: flex-start;
		}
		.remove-panel {
			left: 12px;
			right: 12px;
			width: auto;
		}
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
		.container,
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
		.container:nth-of-type(2) {
			animation-delay: 80ms;
		}
	}
	@media (prefers-reduced-motion: reduce) {
		.sm * {
			transition: none !important;
		}
	}
	.sm :global(:focus-visible) {
		outline: 2px solid var(--sm-red);
		outline-offset: 3px;
	}
	/* ---- a connected account's card (Spotify) ---- */
	.acct {
		display: flex;
		flex-direction: column;
		gap: 4px;
		max-width: 520px;
		box-sizing: border-box;
		margin-top: 10px;
		padding: 12px 14px 14px;
		background: #fff;
		border: 1px solid var(--sm-line);
		border-radius: 8px;
	}
	.acct .desc {
		display: block;
		margin: 6px 0 6px;
	}
	.acct .card-add {
		margin-top: 6px;
	}
	.acct-note {
		margin: 8px 0 0;
		font-size: 12.5px;
		line-height: 1.4;
		color: var(--sm-soft);
	}
	.acct-list {
		margin: 6px 0 0;
		padding: 0;
		list-style: none;
		display: grid;
		gap: 10px;
	}
	.acct-row {
		padding-top: 8px;
		border-top: 1px solid var(--sm-line);
	}
	.acct-who {
		margin: 0;
		font-size: 14px;
	}
	.acct-acts {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
		align-items: center;
	}
</style>
