<script lang="ts">
	import { enhance } from '$app/forms';
	import { cardState, providerName } from './connections';
	import type { ActionResultLike } from './sources';
	import type { Connection, PluginOut, ProviderStatus } from './types';

	/**
	 * The card for a plugin that reads a connected account (Spotify, ADR-0111), in
	 * the source manager's Add panel. It shows the one state the user is in:
	 * Connect, Connected as <name> with Add and Disconnect, Reconnect, or "not set
	 * up on this instance". Every button is a real form posting to the page's
	 * connection actions (`lib/server/connectionActions.ts`), so it works without
	 * JavaScript; `enhance` only adds the "Opening…" and "Adding…" labels.
	 */
	let {
		plugin,
		genre,
		blurb,
		providers,
		connections,
		notice = null,
		form,
		actionPath = '',
		returnTo
	}: {
		plugin: PluginOut & { auth_provider: string };
		genre: string;
		blurb: string;
		/** Which outside accounts the instance has set up. Omit where they were not loaded. */
		providers?: ProviderStatus[] | null;
		/** This user's connected accounts. Omit where they were not loaded. */
		connections?: Connection[] | null;
		/** What to say after a return from the provider's sign-in. */
		notice?: { kind: 'connected' | 'error'; message: string } | null;
		form?: ActionResultLike | null;
		/** The route that owns the actions: '' for the current page, '/sources' from another. */
		actionPath?: string;
		/** Where the browser comes back to after signing in (setup's sources step); default /sources. */
		returnTo?: string;
	} = $props();

	const provider = $derived(plugin.auth_provider);
	const name = $derived(providerName(provider));
	const card = $derived(cardState(provider, providers, connections));
	/** The account whose Connect, Add or Disconnect is waiting on the server. */
	let acting = $state<string | null>(null);
</script>

<div class="acct" data-provider={provider}>
	<div class="card-top">
		<strong class="card-name">{plugin.name}</strong>
	</div>
	<span class="genre">{genre}</span>
	<p class="desc">{blurb}</p>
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
	{#if card.kind === 'elsewhere'}
		<p class="acct-note">
			Connect {name} from <a href="/sources">your Sources page</a>.
		</p>
	{:else if card.kind === 'not_set_up'}
		<p class="acct-note">
			{name} is not set up on this instance. Ask whoever runs it.
		</p>
	{:else if card.kind === 'connect'}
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
			{#if returnTo}<input type="hidden" name="return_to" value={returnTo} />{/if}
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
			{#each card.accounts as account (account.id)}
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
								{#if returnTo}<input type="hidden" name="return_to" value={returnTo} />{/if}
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
							{#if returnTo}<input type="hidden" name="return_to" value={returnTo} />{/if}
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

<style>
	/* The source manager's card look, repeated here because Svelte scopes styles per
	   component. Colours come from the manager's --sm-* properties, which inherit; elsewhere (setup)
	   they fall back to the app's own --pp-* colours. */
	.card-top { display: flex; gap: 8px; align-items: flex-start; justify-content: space-between; }
	.card-name { font-size: 15px; line-height: 1.25; overflow-wrap: anywhere; }
	.genre {
		margin-top: 3px;
		font: 600 9.5px/1.4 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--sm-tea, var(--pp-tea));
	}
	.desc { margin: 6px 0 6px; font-size: 13px; line-height: 1.35; }
	.err { margin: 8px 0 0; font-size: 14px; font-weight: 700; color: var(--sm-red, var(--pp-red)); }
	.status { margin: 14px 0 0; color: var(--sm-soft, var(--pp-ink-2)); }
	.card-add {
		margin-top: 6px;
		align-self: flex-start;
		cursor: pointer;
		border: 1.5px solid var(--sm-brown, var(--pp-coffee));
		border-radius: 5px;
		background: transparent;
		color: var(--sm-brown, var(--pp-coffee));
		padding: 7px 12px;
		font: 600 10px/1 'Inter', system-ui, sans-serif;
		letter-spacing: 0.14em;
		text-transform: uppercase;
		transition:
			background-color 0.2s,
			color 0.2s;
	}
	.card-add:hover:not(:disabled) { background: var(--sm-brown, var(--pp-coffee)); color: #f6f2ea; }
	.card-add:disabled { opacity: 0.55; cursor: default; }
	.act {
		cursor: pointer;
		border: 0;
		background: none;
		padding: 0;
		font: 600 14px 'Source Serif 4', Georgia, serif;
		color: var(--sm-brown, var(--pp-coffee));
		text-decoration: underline;
		text-decoration-color: var(--sm-tea, var(--pp-tea));
		text-underline-offset: 4px;
	}
	.act:hover { color: var(--sm-tea, var(--pp-tea)); }
	.act:disabled { opacity: 0.6; cursor: default; }

	/* ---- a connected account's card (Spotify) ---- */
	.acct {
		display: flex;
		flex-direction: column;
		gap: 4px;
		max-width: 520px;
		box-sizing: border-box;
		margin-top: 10px;
		padding: 12px 14px 14px;
		/* Warm paper with a little grain (the desk's, lighter), not flat white. */
		background: #fdfaf2 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='120' height='120'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.9' numOctaves='2'/%3E%3CfeColorMatrix values='0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0.05 0'/%3E%3C/filter%3E%3Crect width='120' height='120' filter='url(%23n)'/%3E%3C/svg%3E");
		border: 1px solid var(--sm-line, var(--pp-edge));
		border-radius: 8px;
	}
	.acct-note {
		margin: 8px 0 0;
		font-size: 12.5px;
		line-height: 1.4;
		color: var(--sm-soft, var(--pp-ink-2));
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
		border-top: 1px solid var(--sm-line, var(--pp-edge));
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
