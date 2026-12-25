<script lang="ts">
	import { enhance } from '$app/forms';
	import { onMount, tick } from 'svelte';
	import type { Connection, PluginOut, ProviderStatus, StarterSource } from '../paper/types';
	import type { ActionResultLike } from '../paper/sources';
	import SourceAuthAffordance from './SourceAuthAffordance.svelte';
	import { authLabel } from './sourceAuth';
	import {
		buildCapabilities,
		localPreview,
		mergePreview,
		previewRequest,
		quickAddPlan,
		quickAddResult,
		quickMenuItems,
		type ExistingSourceRef,
		type PreviewHook,
		type QuickCapability,
		type QuickMenuEntry,
		type SourcePreview
	} from './quickAdd';

	let {
		catalog,
		plugins,
		providers = null,
		connections = null,
		actionPath,
		slug,
		existing = [],
		form = null,
		uid = 'quick',
		previewHook = null
	}: {
		catalog: StarterSource[];
		plugins: PluginOut[];
		providers?: ProviderStatus[] | null;
		connections?: Connection[] | null;
		actionPath: string;
		slug: string;
		existing?: ExistingSourceRef[];
		form?: ActionResultLike | null;
		uid?: string;
		previewHook?: PreviewHook | null;
	} = $props();

	let query = $state('');
	let open = $state(false);
	let browseAll = $state(false);
	let active = $state(-1);
	let busy = $state(false);
	let hydrated = $state(false);
	let touched = $state(false);
	let hookPreview = $state<SourcePreview | null>(null);
	let hookRetry = $state(0);
	let suppressFocus = false;
	let previewSeq = 0;
	let activeController: AbortController | null = null;
	let localStatus = $state<{ kind: 'error' | 'ok'; text: string } | null>(null);
	let inputEl: HTMLInputElement | undefined = $state();

	onMount(() => { hydrated = true; });

	const capabilities = $derived(buildCapabilities({ plugins, providers, connections, actionPath, slug }));
	const plan = $derived(quickAddPlan(query, { capabilities, catalog }));
	const local = $derived(localPreview(plan, { capabilities, catalog, existing }));
	const request = $derived(previewRequest(plan, { capabilities, catalog }));
	const preview = $derived(hookPreview ?? local);
	const previewCapability = $derived.by(() => {
		if (plan.kind === 'setup') return capabilities.find((cap) => cap.id === plan.pluginId) ?? null;
		if (preview.provider) return capabilities.find((cap) => cap.name === preview.provider) ?? null;
		return null;
	});
	const loading = $derived(preview.status === 'loading');
	const menuItems = $derived(quickMenuItems(browseAll ? '' : query, capabilities, catalog));
	const menuId = $derived(`quick-menu-${uid}`);
	const activeItem = $derived(open && active >= 0 ? (menuItems[active] ?? null) : null);
	const menuVisible = $derived.by(() => {
		if (!open || menuItems.length === 0) return false;
		if (browseAll) return true;
		const trimmed = query.trimStart();
		if (trimmed.startsWith('@') && /\s/.test(trimmed)) return false;
		return true;
	});
	const formAction = $derived(actionPath + (plan.formAction ?? '?/addSource'));
	const serverResult = $derived(quickAddResult(form));
	const shownStatus = $derived(localStatus ?? (touched ? null : serverResult));
	const canSubmit = $derived(!busy && (!hydrated || (preview.submitAllowed && !loading)));
	const submitLabel = $derived(busy ? 'Checking…' : hydrated ? preview.submitLabel : 'Add source');

	function previewKicker(state: SourcePreview): string {
		if (state.status === 'loading') return 'Checking';
		if (state.duplicate) return 'Already added';
		if (state.status === 'ready') return 'Ready to add';
		if (state.status === 'try') return 'Best-effort check';
		if (state.status === 'empty') return 'No items found';
		if (state.status === 'unsupported') return 'Not supported here';
		if (state.status === 'error') return 'Preview error';
		return 'Source';
	}

	$effect(() => {
		const hook = previewHook;
		const req = request;
		const fallback = local;
		const retry = hookRetry;
		if (!hydrated || !hook || !req) {
			activeController?.abort();
			activeController = null;
			hookPreview = null;
			return;
		}
		const seq = ++previewSeq;
		activeController?.abort();
		const controller = new AbortController();
		activeController = controller;
		hookPreview = {
			...fallback,
			status: 'loading',
			submitAllowed: false,
			submitLabel: 'Checking…',
			items: [],
			itemCount: undefined,
			message: undefined,
			warnings: []
		};
		const timer = setTimeout(async () => {
			try {
				const result = await hook(req, { signal: controller.signal });
				if (seq !== previewSeq) return;
				hookPreview = mergePreview(fallback, result);
			} catch (error) {
				if (seq !== previewSeq) return;
				if ((error as { name?: string })?.name === 'AbortError') return;
				hookPreview = {
					...fallback,
					status: 'try',
					submitAllowed: fallback.submitAllowed,
					submitLabel: fallback.submitLabel || 'Try adding',
					message: 'The live preview could not be loaded. Add will still verify this source on the server.',
					warnings: [...fallback.warnings, 'Preview request failed.']
				};
			}
		}, 200);
		return () => {
			clearTimeout(timer);
			controller.abort();
			if (activeController === controller) activeController = null;
			void retry;
		};
	});

	function cancelPreview() {
		previewSeq += 1;
		activeController?.abort();
		activeController = null;
		hookPreview = null;
	}

	function retryPreview() {
		hookRetry += 1;
	}

	function focusInput() {
		suppressFocus = true;
		inputEl?.focus();
		const end = inputEl?.value.length ?? 0;
		inputEl?.setSelectionRange(end, end);
	}

	function onFocus() {
		if (suppressFocus) {
			suppressFocus = false;
			return;
		}
		if (!open) {
			open = true;
			browseAll = false;
		}
	}

	function onInput() {
		touched = true;
		localStatus = null;
		browseAll = false;
		active = -1;
		open = true;
	}

	function onFocusOut(event: FocusEvent) {
		const host = event.currentTarget as HTMLElement;
		const next = event.relatedTarget as Node | null;
		if (!next || !host.contains(next)) {
			open = false;
			browseAll = false;
			active = -1;
		}
	}

	function choose(item: QuickMenuEntry) {
		query = item.value;
		browseAll = false;
		open = false;
		active = -1;
		touched = true;
		localStatus = null;
		void tick().then(focusInput);
	}

	function chooseCapability(event: MouseEvent, cap: QuickCapability) {
		if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
		event.preventDefault();
		query = '@' + cap.name + ' ';
		browseAll = false;
		open = false;
		active = -1;
		touched = true;
		localStatus = null;
		void tick().then(focusInput);
	}

	function togglePicker() {
		if (open && browseAll) {
			open = false;
			browseAll = false;
			active = -1;
			return;
		}
		browseAll = true;
		open = true;
		active = 0;
		void tick().then(focusInput);
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape') {
			if (open) {
				event.preventDefault();
				open = false;
				browseAll = false;
				active = -1;
			}
			return;
		}
		if (event.key === 'ArrowDown') {
			event.preventDefault();
			if (!open || !menuVisible) {
				if (menuItems.length) {
					open = true;
					active = 0;
				}
				return;
			}
			active = active < menuItems.length - 1 ? active + 1 : 0;
			return;
		}
		if (event.key === 'ArrowUp') {
			event.preventDefault();
			if (!open || !menuVisible) {
				if (menuItems.length) {
					open = true;
					active = menuItems.length - 1;
				}
				return;
			}
			active = active > 0 ? active - 1 : menuItems.length - 1;
			return;
		}
		if (event.key === 'Enter') {
			if (menuVisible && active >= 0 && menuItems[active]) {
				event.preventDefault();
				choose(menuItems[active]);
			}
			return;
		}
		if (event.key === 'Tab') {
			open = false;
			browseAll = false;
			active = -1;
		}
	}
</script>

<section class="ps-quick" aria-label="Quick add a source" aria-busy={busy}>
	<header class="ps-quick-head">
		<h2 class="ps-quick-title">Quick add a source</h2>
		<p class="ps-quick-sub">Type @ to choose a supported source, then a handle, query or link. Or pick from the live catalog.</p>
	</header>
	<form
		method="POST"
		action={formAction}
		class="ps-quick-form"
		aria-label="Quick add a source"
		data-testid="quick-add-form"
		use:enhance={({ cancel }) => {
			if (plan.kind === 'blocked' || plan.kind === 'empty') {
				localStatus = { kind: 'error', text: plan.hint };
				cancel();
				return;
			}
			if (!plan.formAction) {
				cancel();
				return;
			}
			busy = true;
			localStatus = null;
			open = false;
			browseAll = false;
			active = -1;
			return async ({ result, update }) => {
				try {
					if (result.type === 'failure') {
						const data = result.data as { message?: string } | undefined;
						localStatus = { kind: 'error', text: data?.message ?? 'The source was not added.' };
						await update({ reset: false });
					} else if (result.type === 'success') {
						const data = result.data as { action?: string; added?: string; already?: boolean } | undefined;
						if (data?.action === 'addSource' && typeof data.added === 'string') {
							localStatus = {
								kind: 'ok',
								text: data.already
									? 'Already following ' + data.added + '.'
									: 'Following ' + data.added + '. It is fetched before your next edition.'
							};
							query = '';
						}
						await update({ reset: false });
					} else {
						await update({ reset: false });
						if (result.type === 'redirect') {
							localStatus = { kind: 'ok', text: 'Added. The source is now in your Sources list.' };
						}
					}
				} finally {
					busy = false;
				}
			};
		}}
	>
		{#if plan.kind === 'setup'}
			<input type="hidden" name="plugin_id" value={plan.pluginId} />
			<input type="hidden" name="identity" value={plan.identity} />
		{/if}
		<div class="ps-quick-anchor" onfocusout={onFocusOut}>
		<div class="ps-quick-field">
			<button
				type="button"
				class="ps-quick-picker"
				aria-label="Supported sources"
				aria-expanded={menuVisible}
				aria-controls={menuId}
				onclick={togglePicker}
			>@</button>
			<input
				bind:this={inputEl}
				id={`quick-input-${uid}`}
				type="text"
				name="source"
				bind:value={query}
				oninput={onInput}
				onfocus={onFocus}
				onkeydown={onKeydown}
				role="combobox"
				aria-expanded={menuVisible}
				aria-controls={menuId}
				aria-autocomplete="list"
				aria-activedescendant={activeItem ? `${menuId}-${activeItem.id}` : undefined}
				aria-label="Add a source"
				placeholder="@ source, handle, or link"
				autocomplete="off"
				autocapitalize="none"
				spellcheck="false"
			/>
			<button type="submit" class="ps-btn ps-btn-primary ps-quick-submit" disabled={!canSubmit}>{submitLabel}</button>
		</div>
		<div class="ps-quick-pop" class:is-open={menuVisible}>
			<div class="ps-quick-pop-clip">
				<ul id={menuId} class="ps-quick-menu" role="listbox" aria-label="Supported sources and catalog" aria-hidden={!menuVisible}>
					{#each menuItems as item, index (item.id)}
						{@const prev = index > 0 ? menuItems[index - 1] : null}
						{@const cap = capabilities.find((one) => 'cap-' + one.id === item.id)}
						{#if !prev || prev.kind !== item.kind}
							<li class="ps-quick-menu-label" role="presentation">{item.kind === 'capability' ? 'Sources' : 'Live catalog'}</li>
						{/if}
						<li role="presentation">
							<button
								type="button"
								role="option"
								id={`${menuId}-${item.id}`}
								class="ps-quick-option"
								aria-selected={activeItem?.id === item.id}
								onclick={() => choose(item)}
							><b>{item.label}</b><span>{item.detail}</span>{#if cap && cap.auth.kind !== 'none'}<em class="ps-quick-option-auth">{authLabel(cap.auth)}</em>{/if}</button>
						</li>
					{/each}
				</ul>
			</div>
		</div>
		</div>
	</form>
	<div class="ps-quick-chips">
		<span class="ps-quick-chips-label">Sources</span>
		{#each capabilities as cap (cap.id)}
			<span class="ps-quick-cap">
				<a class="ps-quick-chip" href={cap.href} onclick={(event) => chooseCapability(event, cap)}>@{cap.name}</a>
				{#if cap.auth.kind !== 'none'}
					<SourceAuthAffordance plugin={cap.plugin} {providers} {connections} {actionPath} sourcesHref={`/papers/${encodeURIComponent(slug)}/sources`} {form} uid={`${uid}-${cap.id}`} />
				{/if}
			</span>
		{/each}
		{#if catalog.length}
			<button type="button" class="ps-quick-chip ps-quick-chip-alt" aria-expanded={menuVisible} aria-controls={menuId} onclick={togglePicker}>Catalog · {catalog.length}</button>
		{/if}
	</div>

	{#if preview.status !== 'idle'}
		<div class="ps-preview" data-state={preview.status} aria-live="polite">
			{#if preview.status === 'loading'}
				<div class="ps-preview-skeleton" aria-label="Checking the source">
					<span></span><span></span><span></span>
				</div>
				<p class="ps-preview-message">Checking the source… <button type="button" class="ps-preview-action" onclick={cancelPreview}>Cancel</button></p>
			{:else}
				<header class="ps-preview-head">
					<span class="ps-preview-kicker">{previewKicker(preview)}</span>
					<span class="ps-preview-head-right">
						{#if preview.provider}<strong class="ps-preview-provider">{preview.provider}</strong>{/if}
						{#if previewCapability && previewCapability.auth.kind !== 'none'}
							<SourceAuthAffordance plugin={previewCapability.plugin} {providers} {connections} {actionPath} sourcesHref={`/papers/${encodeURIComponent(slug)}/sources`} {form} uid={`${uid}-preview-${previewCapability.id}`} />
						{/if}
					</span>
				</header>
				{#if preview.title || preview.canonical || preview.feeds.length || preview.itemCount != null}
					<dl class="ps-preview-meta">
						{#if preview.title}<div><dt>Title</dt><dd>{preview.title}</dd></div>{/if}
						{#if preview.canonical}<div><dt>Canonical</dt><dd>{preview.canonical}</dd></div>{/if}
						{#if preview.feeds.length}
							<div><dt>{preview.feeds.length === 1 ? 'Feed' : 'Feeds'}</dt><dd>{#each preview.feeds as feed, index (`${index}-${feed}`)}<span>{feed}</span>{/each}</dd></div>
						{/if}
						{#if preview.itemCount != null}<div><dt>Items</dt><dd>{preview.itemCount}{#if preview.partial} so far{/if}</dd></div>{/if}
					</dl>
				{/if}
				{#if preview.description}<p class="ps-preview-desc">{preview.description}</p>{/if}
				{#if preview.items.length}
					<ul class="ps-preview-items">
						{#each preview.items as item (item.id)}
							<li class="ps-preview-item">
								{#if item.image_url}<img class="ps-preview-thumb" src={item.image_url} alt="" loading="lazy" referrerpolicy="no-referrer" />{/if}
								<div>
									{#if item.url}<a href={item.url} target="_blank" rel="noopener noreferrer nofollow">{item.title}</a>{:else}<span>{item.title}</span>{/if}
									{#if item.summary}<small>{item.summary}</small>{/if}
								</div>
							</li>
						{/each}
					</ul>
				{/if}
				{#if preview.message}
					<p class="ps-preview-message" role={preview.status === 'error' ? 'alert' : undefined}>{preview.message}</p>
				{/if}
				{#if preview.warnings.length}
					<ul class="ps-preview-warnings">{#each preview.warnings as warning, index (`${index}-${warning}`)}<li>{warning}</li>{/each}</ul>
				{/if}
				{#if preview.requires && preview.status === 'unsupported'}
					<p class="ps-preview-requires">Needs: {preview.requires}</p>
				{/if}
				{#if preview.link && preview.linkLabel}
					<a class="ps-preview-action" href={preview.link}>{preview.linkLabel}</a>
				{/if}
				{#if preview.status === 'error' && previewHook}
					<button type="button" class="ps-preview-action" onclick={retryPreview}>Try preview again</button>
				{/if}
			{/if}
		</div>
	{/if}

	{#if shownStatus}
		<p class={shownStatus.kind === 'error' ? 'ps-quick-note ps-quick-error' : 'ps-quick-note ps-quick-ok'} role={shownStatus.kind === 'error' ? 'alert' : 'status'}>
			<strong>{shownStatus.kind === 'error' ? 'Not added' : 'Added'}</strong> {shownStatus.text}
		</p>
	{/if}
</section>
