<script lang="ts">
	import { enhance } from '$app/forms';
	import { cardState, providerName } from './connections';
	import type { ActionResultLike } from './sources';
	import type { Connection, PluginOut, ProviderStatus } from './types';

	/**
	 * The card for a plugin that reads a connected account (Spotify, ADR-0118), in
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
		actionPath = ''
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
	} = $props();

	const provider = $derived(plugin.auth_provider);
	const name = $derived(providerName(provider));
	const card = $derived(cardState(provider, providers, connections));
	/** The instance's app for this provider, and whether this reader may set it (ADR-0128). */
	const instance = $derived(providers?.find((one) => one.provider === provider) ?? null);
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
			{#if instance?.can_manage}
				This instance has no {name} app yet. Set it up below.
			{:else}
				{name} is not set up on this instance. Ask whoever runs it.
			{/if}
		</p>
		{#if instance?.can_manage}
			<details class="setup" data-setup={provider}>
				<summary>Set up {name} for this instance</summary>
				<form
					method="POST"
					action={`${actionPath}?/setInstanceApp`}
					use:enhance={() => {
						acting = 'setup';
						return async ({ update }) => {
							await update({ reset: false });
							acting = null;
						};
					}}
				>
					<label class="field">
						<span>Client id</span>
						<input name="client_id" autocomplete="off" required maxlength="200" />
					</label>
					<label class="field">
						<span>Client secret</span>
						<input
							name="client_secret"
							type="password"
							autocomplete="off"
							required
							maxlength="200"
						/>
					</label>
					<label class="field">
						<span>Address readers reach this site on</span>
						<input
							name="public_base_url"
							autocomplete="off"
							required
							maxlength="300"
							placeholder="http://127.0.0.1:5173"
							value={instance?.public_base_url ?? ''}
						/>
					</label>
					<button class="card-add" disabled={acting === 'setup'}>
						{acting === 'setup' ? 'Storing…' : 'Store credentials'}
					</button>
					<p class="acct-note">
						Stored encrypted on this instance, not in a file. Register
						<code>{(instance?.public_base_url ?? 'http://127.0.0.1:5173') +
							'/connect/spotify/callback'}</code>
						on the app. Use the 127.0.0.1 address, never <code>localhost</code>.
					</p>
				</form>
			</details>
		{/if}
	{:else if card.kind === 'connect'}
		{#if instance?.can_manage}
			<details class="setup" data-setup={provider}>
				<summary>Instance credentials</summary>
				<p class="acct-note">
					Client id <code>{instance.client_id ?? '(unset)'}</code>, stored
					{instance.source === 'database' ? 'on this instance' : 'in the environment'}.
					{#if instance.redirect_uri}
						The app&rsquo;s redirect URI is
						<code>{instance.redirect_uri}</code>.
					{/if}
				</p>
				<form
					method="POST"
					action={`${actionPath}?/clearInstanceApp`}
					use:enhance={() => {
						acting = 'clear';
						return async ({ update }) => {
							await update({ reset: false });
							acting = null;
						};
					}}
				>
					<button class="act" disabled={acting === 'clear'}>
						{acting === 'clear' ? 'Clearing…' : 'Forget these credentials'}
					</button>
				</form>
			</details>
		{/if}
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

<style>
	/* The source manager's card look, repeated here because Svelte scopes styles per
	   component. Colours come from the manager's --sm-* properties, which inherit. */
	/* Setup (ADR-0128): quiet by default — a details element, so the card keeps its
	   one-line promise for readers who cannot act on it. */
	.setup { margin-top: 12px; }
	.setup > summary {
		cursor: pointer;
		padding: 2px 0;
		font: 600 9.5px/1.5 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--sm-tea);
	}
	.setup form { display: grid; gap: 12px; margin-top: 12px; }
	/* A label sits on its own line with room to breathe: at 11px the caption reads
	   as part of the field, not as a second thing touching the border. */
	.field { display: grid; gap: 6px; }
	.field > span {
		font: 500 11px/1.3 'Inter', system-ui, sans-serif;
		letter-spacing: 0.02em;
		color: var(--sm-muted, #6b6153);
	}
	.field > input {
		font: inherit;
		font-size: 13px;
		padding: 9px 11px;
		border: 1px solid var(--sm-rule, #d8cfc0);
		border-radius: 8px;
		background: var(--sm-paper, #fffdf8);
		color: inherit;
		transition: border-color 120ms ease, box-shadow 120ms ease;
	}
	.field > input:focus-visible {
		outline: none;
		border-color: var(--sm-tea);
		box-shadow: 0 0 0 3px color-mix(in srgb, var(--sm-tea) 22%, transparent);
	}
	.setup code {
		font-size: 11px;
		overflow-wrap: anywhere;
		word-break: break-all;
	}
	.card-top { display: flex; gap: 8px; align-items: flex-start; justify-content: space-between; }
	.card-name { font-size: 15px; line-height: 1.25; overflow-wrap: anywhere; }
	.genre {
		margin-top: 3px;
		font: 600 9.5px/1.4 'Inter', system-ui, sans-serif;
		letter-spacing: 0.12em;
		text-transform: uppercase;
		color: var(--sm-tea);
	}
	.desc { margin: 6px 0 6px; font-size: 13px; line-height: 1.35; }
	.err { margin: 8px 0 0; font-size: 14px; font-weight: 700; color: var(--sm-red); }
	.status { margin: 14px 0 0; color: var(--sm-soft); }
	.card-add {
		margin-top: 6px;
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
	.card-add:hover:not(:disabled) { background: var(--sm-brown); color: #f6f2ea; }
	.card-add:disabled { opacity: 0.55; cursor: default; }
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
	}
	.act:hover { color: var(--sm-tea); }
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
		background: #fff;
		border: 1px solid var(--sm-line);
		border-radius: 8px;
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
