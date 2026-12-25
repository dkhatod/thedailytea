<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount, tick } from 'svelte';
	import { cardState } from '../paper/connections';
	import type { ActionResultLike } from '../paper/sources';
	import type { Connection, PluginOut, ProviderStatus } from '../paper/types';
	import { clearName, secretName } from '../settings/schemaForm';
	import { authLabel, authOf, keyTriggerLabel } from './sourceAuth';

	let {
		plugin = null,
		providers = null,
		connections = null,
		actionPath = '',
		saveAction = '?/save',
		sourceId = null,
		form = null,
		sourcesHref = '/sources',
		uid = 'auth'
	}: {
		plugin?: PluginOut | null;
		providers?: ProviderStatus[] | null;
		connections?: Connection[] | null;
		actionPath?: string;
		saveAction?: string;
		sourceId?: string | null;
		form?: ActionResultLike | null;
		sourcesHref?: string;
		uid?: string;
	} = $props();

	let hydrated = $state(false);
	let open = $state(false);
	let busy = $state<string | null>(null);
	let localStatus = $state<{ kind: 'error' | 'ok'; text: string } | null>(null);
	let loadingSettings = $state(false);
	let settingsError = $state<string | null>(null);
	let stored = $state<Record<string, boolean>>({});
	let currentConfig = $state<Record<string, unknown> | null>(null);
	let drafts = $state<Record<string, string>>({});
	let clears = $state<Record<string, boolean>>({});
	let detailsEl: HTMLDetailsElement | undefined = $state();
	let summaryEl: HTMLElement | undefined = $state();
	let popEl: HTMLElement | undefined = $state();
	let pointerDown = false;
	let suppressFocusOpen = false;

	onMount(() => { hydrated = true; });

	const auth = $derived(authOf(plugin));
	const hasAuth = $derived(auth.kind !== 'none' && Boolean(plugin));
	const label = $derived(plugin?.name ?? auth.providerLabel ?? 'Source');
	const card = $derived(
		auth.kind === 'account_login' && auth.provider
			? cardState(auth.provider, providers, connections)
			: null
	);
	const triggerText = $derived.by(() => {
		if (auth.kind !== 'account_login') return '';
		if (!card) return 'Sign in';
		if (card.kind === 'connect') return 'Connect';
		if (card.kind === 'accounts') {
			return card.accounts.some((account) => account.status !== 'connected') ? 'Reconnect' : 'Connected';
		}
		if (card.kind === 'not_set_up') return 'Setup';
		return 'Sources';
	});
	const triggerLabel = $derived(
		auth.kind === 'account_login' ? triggerText + ' ' + label : keyTriggerLabel(auth, label)
	);
	const popId = $derived('ps-auth-pop-' + uid);
	const serverError = $derived.by(() => {
		if (!form || typeof form !== 'object' || !('action' in form)) return null;
		const action = String((form as { action?: unknown }).action ?? '');
		if (!['connectProvider', 'disconnectProvider', 'addConnected', 'save', 'saveSource'].includes(action)) return null;
		return 'message' in form && typeof (form as { message?: unknown }).message === 'string'
			? (form as { message: string }).message
			: null;
	});

	function openDetails() {
		if (!detailsEl) return;
		detailsEl.open = true;
		open = true;
	}

	function close(returnFocus = true) {
		if (detailsEl) detailsEl.open = false;
		open = false;
		busy = null;
		localStatus = null;
		drafts = {};
		clears = {};
		if (returnFocus && summaryEl) {
			suppressFocusOpen = true;
			summaryEl.focus();
			void tick().then(() => { suppressFocusOpen = false; });
		}
	}

	function onToggle() {
		open = Boolean(detailsEl?.open);
		if (!open) {
			localStatus = null;
			drafts = {};
			clears = {};
		}
	}

	function onSummaryFocus() {
		if (hydrated && !open && !suppressFocusOpen && !pointerDown) openDetails();
	}

	function onSummaryClick(event: MouseEvent) {
		event.preventDefault();
		if (detailsEl?.open) close(true);
		else openDetails();
		pointerDown = false;
	}

	function onSummaryPointerDown() {
		pointerDown = true;
	}

	function onWindowPointerUp() {
		pointerDown = false;
	}

	function onWindowKeydown(event: KeyboardEvent) {
		if (!open) return;
		if (event.key === 'Escape') {
			event.preventDefault();
			close(true);
			return;
		}
		if (event.key === 'Tab' && popEl) {
			const focusables = [...popEl.querySelectorAll<HTMLElement>('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled])')]
				.filter((element) => element.offsetParent !== null);
			if (!focusables.length) return;
			const first = focusables[0];
			const last = focusables[focusables.length - 1];
			if (event.shiftKey && document.activeElement === first) {
				event.preventDefault();
				last.focus();
			} else if (!event.shiftKey && document.activeElement === last) {
				event.preventDefault();
				first.focus();
			}
		}
	}

	function onWindowPointerDown(event: PointerEvent) {
		if (!open) return;
		const target = event.target as Node | null;
		if (target && detailsEl && !detailsEl.contains(target)) close(false);
	}

	$effect(() => {
		if (!hydrated || !open || !sourceId || (auth.kind !== 'optional_key' && auth.kind !== 'required_key')) return;
		const controller = new AbortController();
		loadingSettings = true;
		settingsError = null;
		fetch('/api/sources/' + encodeURIComponent(sourceId) + '/settings', { signal: controller.signal, cache: 'no-store' })
			.then(async (response) => {
				const body = await response.json().catch(() => null);
				if (!response.ok) throw new Error(typeof body?.message === 'string' ? body.message : 'The source settings could not be read.');
				currentConfig = body?.config && typeof body.config === 'object' ? body.config : {};
				const secrets = body?.secrets && typeof body.secrets === 'object' ? body.secrets : {};
				stored = Object.fromEntries(auth.fields.map((field) => [field.name, Boolean(secrets[field.name]?.set)]));
			})
			.catch((error) => {
				if ((error as { name?: string })?.name === 'AbortError') return;
				settingsError = error instanceof Error ? error.message : 'The source settings could not be read.';
			})
			.finally(() => {
				if (!controller.signal.aborted) loadingSettings = false;
			});
		return () => controller.abort();
	});

	$effect(() => {
		if (!open || !hydrated || !popEl) return;
		void tick().then(() => {
			const target = popEl?.querySelector<HTMLElement>('input:not([type="hidden"]), button, a[href]');
			if (target && detailsEl?.contains(document.activeElement)) target.focus();
		});
	});
</script>

<svelte:window onkeydown={onWindowKeydown} onpointerdown={onWindowPointerDown} onpointerup={onWindowPointerUp} />

{#if hasAuth}
	<details class="ps-auth" bind:this={detailsEl} ontoggle={onToggle}>
		<summary
			class="ps-auth-trigger"
			class:is-login={auth.kind === 'account_login'}
			aria-label={triggerLabel}
			title={triggerLabel}
			aria-controls={popId}
			bind:this={summaryEl}
			onpointerdown={onSummaryPointerDown}
			onfocus={onSummaryFocus}
			onclick={onSummaryClick}
			onkeydown={(event) => {
				if (event.key === 'Enter' || event.key === ' ') {
					event.preventDefault();
					if (detailsEl?.open) close(true);
					else openDetails();
				}
			}}
		>
			<svg class="ps-auth-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
				{#if auth.kind === 'account_login'}
					<path d="M10 17l5-5-5-5M15 12H3" /><path d="M14 3h5a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-5" />
				{:else}
					<circle cx="8" cy="15" r="3.5" /><path d="M10.5 12.5 20 3M16 7l3 3M13 10l2 2" />
				{/if}
			</svg>
			{#if auth.kind === 'account_login'}<span class="ps-auth-trigger-text">{triggerText}</span>{/if}
		</summary>
		<div class="ps-auth-pop" id={popId} role="dialog" aria-label={label + ' authentication'} bind:this={popEl}>
			<header class="ps-auth-head">
				<div>
					<strong class="ps-auth-title">{label}</strong>
					<span class="ps-auth-kind">{authLabel(auth)}</span>
				</div>
				<button type="button" class="ps-auth-close" aria-label="Close authentication" onclick={() => close(true)}>×</button>
			</header>

			{#if localStatus}
				<p class={localStatus.kind === 'error' ? 'ps-auth-error' : 'ps-auth-ok'} role={localStatus.kind === 'error' ? 'alert' : 'status'}>{localStatus.text}</p>
			{:else if serverError}
				<p class="ps-auth-error" role="alert">{serverError}</p>
			{/if}

			{#if auth.kind === 'account_login' && auth.provider}
				<p class="ps-auth-desc">Needs an account connection: sign in on {label}'s own page. The paper keeps a read-only link, never your password.</p>
				{#if card?.kind === 'connect'}
					<form method="POST" action={`${actionPath}?/connectProvider`} use:enhance={() => {
						busy = 'connect';
						return async ({ update }) => {
							try { await update({ reset: false }); } finally { busy = null; }
						};
					}}>
						<input type="hidden" name="provider" value={auth.provider} />
						<button type="submit" class="ps-auth-btn" disabled={busy !== null}>{busy === 'connect' ? 'Opening…' : 'Connect ' + label}</button>
					</form>
				{:else if card?.kind === 'accounts'}
					{#each card.accounts as account (account.id)}
						<div class="ps-auth-account">
							<strong>{account.display_name}</strong>
							<span>{account.status === 'connected' ? 'Connected' : 'Needs reconnect'}</span>
							{#if sourceId}
								<form method="POST" action={`${actionPath}?/connectProvider`} use:enhance={() => {
									busy = 'reconnect:' + account.id;
									return async ({ update }) => {
										try { await update({ reset: false }); } finally { busy = null; }
									};
								}}>
									<input type="hidden" name="provider" value={auth.provider} />
									<button type="submit" class="ps-auth-btn" disabled={busy !== null}>{busy ? 'Opening…' : 'Reconnect ' + label}</button>
								</form>
							{:else}
								<form method="POST" action={`${actionPath}?/addConnected`} use:enhance={() => {
									busy = 'add:' + account.id;
									return async ({ update }) => {
										try { await update({ reset: false }); } finally { busy = null; }
									};
								}}>
									<input type="hidden" name="provider" value={auth.provider} />
									<input type="hidden" name="connection_id" value={account.id} />
									<input type="hidden" name="display_name" value={account.display_name} />
									<button type="submit" class="ps-auth-btn" disabled={busy !== null}>{busy ? 'Adding…' : 'Add ' + label + ' source'}</button>
								</form>
								<form method="POST" action={`${actionPath}?/connectProvider`} use:enhance={() => {
									busy = 'reconnect:' + account.id;
									return async ({ update }) => {
										try { await update({ reset: false }); } finally { busy = null; }
									};
								}}>
									<input type="hidden" name="provider" value={auth.provider} />
									<button type="submit" class="ps-auth-btn ps-auth-btn-ghost" disabled={busy !== null}>Reconnect</button>
								</form>
							{/if}
						</div>
					{/each}
				{:else if card?.kind === 'not_set_up'}
					<p class="ps-auth-desc">{label} is not set up on this instance. Ask whoever runs it.</p>
				{:else}
					<p class="ps-auth-desc">{label} connects your account on the Sources page.</p>
				{/if}
				<a class="ps-auth-link" href={sourcesHref}>Open Sources</a>
			{:else}
				{#each auth.fields as field (field.name)}
					<section class="ps-auth-field">
						<header class="ps-auth-field-head">
							<strong>{field.label}</strong>
							<span class="ps-auth-kind">{field.required ? 'Required key' : 'Optional key'}</span>
						</header>
						{#if field.description}<p class="ps-auth-desc">{field.description}</p>{/if}
						{#if !sourceId}
							<p class="ps-auth-note">Add the source first. Then save this key in its source settings.</p>
						{:else if loadingSettings}
							<p class="ps-auth-note" role="status">Checking the stored key…</p>
						{:else if settingsError}
							<p class="ps-auth-error" role="alert">{settingsError}</p>
							<a class="ps-auth-link" href={`${actionPath}?settings=${encodeURIComponent(sourceId)}`}>Open source settings</a>
						{:else if currentConfig}
							<p class={stored[field.name] ? 'ps-auth-stored' : 'ps-auth-note'}>{stored[field.name] ? 'Stored — we never show it again.' : 'Not stored yet.'}</p>
							<form method="POST" action={`${actionPath}${saveAction}`} use:enhance={({ formData, cancel }) => {
								const value = String(formData.get(secretName(field.name)) ?? '');
								const clearing = !value.trim() && formData.has(clearName(field.name));
								if (!value.trim() && !clearing) {
									localStatus = { kind: 'error', text: 'Type a key first, or choose Clear.' };
									cancel();
									return;
								}
								busy = field.name;
								localStatus = null;
								return async ({ result, update }) => {
									try {
										if (result.type === 'failure') {
											const data = result.data as { message?: string; errors?: { field?: string; code?: string }[] } | undefined;
											const codes = (data?.errors ?? []).map((error) => (error.field ?? 'key') + ' ' + (error.code ?? 'invalid')).join(', ');
											localStatus = { kind: 'error', text: (data?.message ?? 'The key was not saved.') + (codes ? ' ' + codes : '') };
										} else if (result.type === 'success') {
											const data = result.data as { settings?: { secrets?: Record<string, { set?: boolean }> } } | undefined;
											const set = data?.settings?.secrets?.[field.name]?.set;
											stored = { ...stored, [field.name]: typeof set === 'boolean' ? set : Boolean(value.trim()) && !clearing };
											drafts = { ...drafts, [field.name]: '' };
											clears = { ...clears, [field.name]: false };
											localStatus = { kind: 'ok', text: clearing ? 'Key cleared.' : 'Key saved. It is stored encrypted and never shown again.' };
										} else {
											await update({ reset: false });
										}
									} finally {
										busy = null;
									}
								};
							}}>
								<input type="hidden" name="source_id" value={sourceId} />
								<input type="hidden" name="config_json" value={JSON.stringify(currentConfig, null, 2)} />
								<input type="hidden" name="original_json" value={JSON.stringify(currentConfig)} />
								<label class="ps-auth-input">
									<span>{stored[field.name] ? 'New value' : 'Value'}</span>
									<input
										type="password"
										name={secretName(field.name)}
										value={drafts[field.name] ?? ''}
										placeholder={stored[field.name] ? 'Leave blank to keep the stored key' : 'Paste the value'}
										required={field.required && !stored[field.name]}
										autocomplete="new-password"
										spellcheck="false"
										oninput={(event) => { drafts = { ...drafts, [field.name]: event.currentTarget.value }; }}
									/>
								</label>
								{#if stored[field.name]}
									<label class="ps-auth-clear">
										<input type="checkbox" name={clearName(field.name)} checked={clears[field.name] ?? false} onchange={(event) => { clears = { ...clears, [field.name]: event.currentTarget.checked }; }} />
										<span>Clear the stored key</span>
									</label>
								{/if}
								<button type="submit" class="ps-auth-btn" disabled={busy !== null}>{busy === field.name ? 'Saving…' : stored[field.name] ? 'Update key' : 'Save key'}</button>
							</form>
						{:else}
							<a class="ps-auth-link" href={`${actionPath}?settings=${encodeURIComponent(sourceId)}`}>Open source settings</a>
						{/if}
					</section>
				{/each}
			{/if}
		</div>
	</details>
{/if}

<style>
	.ps-auth { position: relative; display: inline-flex; }
	.ps-auth-trigger {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 5px;
		min-width: 32px;
		height: 32px;
		padding: 0 5px;
		border: 1.5px solid var(--ps-ink, var(--pp-ink, #1a1817));
		border-radius: 5px;
		background: var(--ps-sheet, var(--pp-paper, #fbf9f4));
		color: var(--ps-ink, var(--pp-ink, #1a1817));
		font: 600 11px/1 var(--ps-font-tool, 'Inter', system-ui, sans-serif);
		letter-spacing: .03em;
		text-transform: uppercase;
		list-style: none;
		cursor: pointer;
	}
	.ps-auth-trigger::-webkit-details-marker { display: none; }
	.ps-auth-trigger:hover { background: var(--ps-ink, var(--pp-ink, #1a1817)); color: var(--ps-ground, var(--pp-paper, #fbf9f4)); }
	.ps-auth-trigger:focus-visible { outline: 2px solid var(--ps-focus, #1e56d8); outline-offset: 2px; }
	.ps-auth-trigger.is-login { width: auto; padding: 0 8px; }
	.ps-auth-icon { flex: none; display: block; }
	.ps-auth-pop {
		position: absolute;
		right: 0;
		top: calc(100% + 6px);
		z-index: 90;
		display: grid;
		gap: 10px;
		width: min(360px, calc(100vw - 32px));
		max-height: min(70dvh, 540px);
		overflow: auto;
		padding: 14px;
		border: 2px solid var(--ps-ink, var(--pp-ink, #1a1817));
		border-radius: var(--ps-radius-sheet, 6px);
		background: var(--ps-sheet, var(--pp-paper, #fbf9f4));
		color: var(--ps-ink, var(--pp-ink, #1a1817));
		box-shadow: var(--ps-shadow-pop, 0 14px 32px rgba(0, 0, 0, .24));
		font: 400 13px/1.45 var(--ps-font-tool, 'Inter', system-ui, sans-serif);
		text-align: left;
	}
	.ps-auth:not([open]) .ps-auth-pop { display: none; }
	.ps-auth-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 10px; }
	.ps-auth-head > div { display: grid; gap: 4px; min-width: 0; }
	.ps-auth-title { color: inherit; font: 600 17px/1.1 var(--ps-font-display, 'Inter', system-ui, sans-serif); letter-spacing: .03em; text-transform: uppercase; overflow-wrap: anywhere; }
	.ps-auth-kind { display: inline-block; justify-self: start; padding: 2px 5px; border: 1px solid currentColor; color: var(--ps-ink-2, var(--pp-ink-2, #4a4540)); font: 600 10px/1.2 var(--ps-font-display, 'Inter', system-ui, sans-serif); letter-spacing: .06em; text-transform: uppercase; }
	.ps-auth-close { display: grid; place-items: center; width: 32px; height: 32px; padding: 0; border: 1.5px solid currentColor; border-radius: 0; background: transparent; color: inherit; font-size: 18px; line-height: 1; cursor: pointer; }
	.ps-auth-close:hover { background: var(--ps-ink, var(--pp-ink, #1a1817)); color: var(--ps-ground, var(--pp-paper, #fbf9f4)); }
	.ps-auth-field { display: grid; gap: 7px; padding-top: 10px; border-top: 1px solid var(--ps-rule, rgba(0,0,0,.25)); }
	.ps-auth-field:first-of-type { padding-top: 0; border-top: 0; }
	.ps-auth-field-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px; }
	.ps-auth-field-head strong { font: 600 14px/1.2 var(--ps-font-reading-strong, Georgia, serif); }
	.ps-auth-desc { margin: 0; color: var(--ps-ink-2, var(--pp-ink-2, #4a4540)); font: 400 13px/1.45 var(--ps-font-reading, Georgia, serif); overflow-wrap: anywhere; }
	.ps-auth-note { margin: 0; color: var(--ps-ink-3, var(--pp-ink-3, #6b645c)); font: 400 12.5px/1.4 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-stored { margin: 0; color: var(--ps-good, #11835c); font: 600 12px/1.4 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-error { margin: 0; color: var(--ps-danger, #b3261e); font: 600 12.5px/1.4 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-ok { margin: 0; color: var(--ps-good, #11835c); font: 600 12.5px/1.4 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-input { display: grid; gap: 4px; color: var(--ps-ink-2, var(--pp-ink-2, #4a4540)); font: 600 10.5px/1 var(--ps-font-display, 'Inter', system-ui, sans-serif); letter-spacing: .06em; text-transform: uppercase; }
	.ps-auth-input input { width: 100%; min-height: 36px; padding: 6px 8px; border: 1.5px solid var(--ps-ink, var(--pp-ink, #1a1817)); border-radius: 0; background: var(--ps-sheet, var(--pp-paper, #fbf9f4)); color: var(--ps-ink, var(--pp-ink, #1a1817)); font: 500 13px/1.2 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-input input:focus-visible { outline: 2px solid var(--ps-focus, #1e56d8); outline-offset: 1px; }
	.ps-auth-clear { display: flex; align-items: center; gap: 6px; color: var(--ps-ink-2, var(--pp-ink-2, #4a4540)); font: 500 12px/1.2 var(--ps-font-tool, 'Inter', system-ui, sans-serif); cursor: pointer; }
	.ps-auth-clear input { width: 16px; height: 16px; accent-color: var(--ps-accent, #1e56d8); }
	.ps-auth-btn { display: inline-flex; align-items: center; justify-content: center; min-height: 36px; padding: 0 12px; border: 1.5px solid var(--ps-ink, var(--pp-ink, #1a1817)); border-radius: 0; background: var(--ps-ink, var(--pp-ink, #1a1817)); color: var(--ps-ground, var(--pp-paper, #fbf9f4)); font: 600 12px/1 var(--ps-font-display, 'Inter', system-ui, sans-serif); letter-spacing: .05em; text-transform: uppercase; cursor: pointer; }
	.ps-auth-btn:hover:not(:disabled) { background: var(--ps-accent, var(--pp-tea, #8e5f2e)); border-color: var(--ps-ink, var(--pp-ink, #1a1817)); color: var(--ps-accent-ink, #fff); }
	.ps-auth-btn:disabled { opacity: .5; cursor: default; }
	.ps-auth-btn-ghost { background: transparent; color: var(--ps-ink, var(--pp-ink, #1a1817)); }
	.ps-auth-account { display: grid; gap: 6px; padding: 8px; border: 1px solid var(--ps-rule, rgba(0,0,0,.25)); }
	.ps-auth-account strong { font: 600 13px/1.2 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-account span { color: var(--ps-ink-2, var(--pp-ink-2, #4a4540)); font: 500 12px/1.2 var(--ps-font-tool, 'Inter', system-ui, sans-serif); }
	.ps-auth-link { display: inline-flex; align-items: center; min-height: 32px; color: var(--ps-accent, var(--pp-tea, #8e5f2e)); font: 600 12px/1.3 var(--ps-font-tool, 'Inter', system-ui, sans-serif); text-underline-offset: 2px; }
	@media (max-width: 640px) {
		.ps-auth-pop { position: fixed; left: 12px; right: 12px; bottom: 12px; top: auto; width: auto; max-height: 72dvh; }
	}
	@media (prefers-reduced-motion: reduce) {
		.ps-auth-trigger, .ps-auth-btn { transition: none; }
	}
</style>
