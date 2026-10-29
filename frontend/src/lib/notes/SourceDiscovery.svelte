<script lang="ts">
	import { onMount, tick } from 'svelte';
	import { searchItems, type ItemSearchResponse, type ItemSearchResult } from '../api/itemSearch';
	import type { KeptMaterial } from '../api/notes';
	import type { SourceIdentity } from '../api/itemVersions';

	let { kept, keptLoading = false, keptProblem, onRetryKept, canAttach, onAttach, onPreview, onClose }: {
		kept: KeptMaterial | null;
		keptLoading?: boolean;
		keptProblem?: string | null;
		onRetryKept?: () => void;
		canAttach: boolean;
		onAttach?: (id: string) => Promise<boolean>;
		onPreview: (identity: SourceIdentity) => void;
		onClose: () => void;
	} = $props();
	let query = $state('');
	let submitted = $state('');
	let page = $state.raw<ItemSearchResponse | null>(null);
	let cursors = $state<(string | null)[]>([null]);
	let index = $state(0);
	let status = $state<'loading' | 'ready' | 'invalid' | 'unavailable'>('loading');
	let actions = $state<Record<string, 'pending' | 'attached' | 'error'>>({});
	let input = $state<HTMLInputElement>();
	let list = $state<HTMLDivElement>();
	let root = $state<HTMLDivElement>();
	let revision = 0;
	let composing = false;
	let live = true;
	let focusItem: string | null = null;
	let pendingText = '';
	let pendingIndex = 0;
	let pendingHistory: (string | null)[] = [null];

	onMount(() => {
		input?.focus();
		void load('', 0, [null]);
		return () => { live = false; revision++; };
	});

	async function load(text: string, target: number, history: (string | null)[]) {
		const request = ++revision;
		pendingText = text;
		pendingIndex = target;
		pendingHistory = history;
		status = 'loading';
		const outcome = await searchItems({ query: text, limit: 20, cursor: history[target] });
		if (!live || request !== revision) return;
		if (!outcome.ok) { status = outcome.kind; return; }
		page = outcome.page;
		submitted = text;
		cursors = history;
		index = target;
		status = 'ready';
	}
	function search() { void load(query, 0, [null]); }
	function retry() { void load(pendingText, pendingIndex, pendingHistory); }
	function editQuery() {
		// A response for the old input cannot replace what the person is typing.
		revision++;
		if (status === 'loading') status = 'ready';
	}
	function next() {
		if (!page?.next_cursor) return;
		void load(submitted, index + 1, [...cursors.slice(0, index + 1), page.next_cursor]);
	}
	function previous() { if (index > 0) void load(submitted, index - 1, cursors); }
	function attached(id: string): boolean { return actions[id] === 'attached' || (kept?.sources.some(source => source.itemId === id) ?? false); }
	const attachBlocked = $derived(!canAttach || !kept || Boolean(keptProblem));
	async function attach(item: ItemSearchResult) {
		if (attachBlocked || !onAttach || actions[item.item_id] === 'pending' || attached(item.item_id)) return;
		actions[item.item_id] = 'pending';
		const success = await onAttach(item.item_id);
		if (!live) return;
		actions[item.item_id] = success ? 'attached' : 'error';
	}
	function preview(item: ItemSearchResult) {
		focusItem = item.item_id;
		onPreview({ kind: 'version', id: item.item_version_id, title: item.title ?? 'Untitled source', provenance: 'preview', sourceName: item.source_name });
	}
	export async function focusSearch() { await tick(); input?.focus({ preventScroll: true }); }
	export async function restoreFocus() {
		await tick();
		const buttons = list?.querySelectorAll<HTMLButtonElement>('[data-preview-id]');
		const button = [...(buttons ?? [])].find(element => element.dataset.previewId === focusItem);
		(button ?? input)?.focus({ preventScroll: true });
	}
	function keyboard(event: KeyboardEvent) {
		if (!root?.contains(document.activeElement) || root.closest('[inert]') || event.defaultPrevented || event.isComposing || event.keyCode === 229) return;
		if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); }
	}
	function date(value: string | null): string {
		if (!value) return 'Date unknown';
		const parsed = new Date(value);
		return Number.isFinite(parsed.getTime()) ? parsed.toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) : 'Date unknown';
	}
</script>

<svelte:window onkeydown={keyboard} />
<div class="discovery" bind:this={root} role="region" aria-label="Find saved reading">
	<div class="discovery-heading"><button class="quiet" onclick={onClose}>Back to sources</button></div>
	<form onsubmit={(event) => { event.preventDefault(); if (!composing) search(); }}>
		<label for="saved-reading-search">Find saved reading</label>
		<div class="search-controls"><input id="saved-reading-search" type="search" bind:this={input} bind:value={query} oninput={editQuery} maxlength="200" autocomplete="off" oncompositionstart={() => composing = true} oncompositionend={() => composing = false} onkeydown={(event) => { if ((event.isComposing || event.keyCode === 229) && event.key === 'Enter') event.preventDefault(); }} /><button type="submit">Search</button></div>
	</form>
	<p class="hint">Search your stored reading. Attachments follow the latest saved version.</p>
	{#if !canAttach}<p role="status" class="message">Save this note before attaching a source.</p>
	{:else if keptLoading && !kept}<p role="status" class="message">Loading kept reading…</p>
	{:else if !kept || keptProblem}<div role="status" class="message"><p>Attached sources are unavailable.</p>{#if onRetryKept}<button onclick={onRetryKept}>Retry kept reading</button>{/if}</div>{/if}
	{#if status === 'loading'}<p role="status" class="message">Searching saved reading…</p>
	{:else if status === 'invalid'}<div role="status" class="message"><p>Search is invalid. Use up to 12 words and 200 characters.</p><button onclick={retry}>Try again</button></div>
	{:else if status === 'unavailable'}<div role="status" class="message"><p>Saved reading could not be searched.</p><button onclick={retry}>Retry search</button></div>
	{:else if page}
		{#if !page.items.length}<p role="status" class="message">{submitted.trim() ? 'No saved reading matches. Try another search.' : 'No saved reading yet.'}</p>
		{:else}
			<div bind:this={list}><ul>
				{#each page.items as item (item.item_id)}
					<li>
						<div class="result-text"><strong>{item.title ?? 'Untitled source'}</strong><span>{item.source_name || 'Unknown source'} · {item.published_at ? `Published ${date(item.published_at)}` : `Saved ${date(item.fetched_at)}`}</span><span>{item.type}</span></div>
						<div class="result-actions"><button data-preview-id={item.item_id} onclick={() => preview(item)}>Preview</button><button disabled={attachBlocked || actions[item.item_id] === 'pending' || attached(item.item_id)} onclick={() => attach(item)}>{attached(item.item_id) ? 'Attached' : actions[item.item_id] === 'pending' ? 'Attaching…' : actions[item.item_id] === 'error' ? 'Retry attach' : 'Attach'}</button></div>
						{#if actions[item.item_id] === 'error'}<p class="failure" role="status">Could not attach. Try again.</p>{/if}
					</li>
				{/each}
			</ul></div>
		{/if}
		<div class="paging"><button disabled={index === 0} onclick={previous}>Previous</button><span>Page {index + 1}</span><button disabled={!page.next_cursor} onclick={next}>Next</button></div>
	{/if}
</div>

<style>
	.discovery { min-width: 0; padding: 12px 16px 24px; color: var(--n-fg); font: 13px/1.45 system-ui, sans-serif; }
	.discovery-heading { margin-bottom: 16px; }
	form label { display: block; font-weight: 600; margin-bottom: 7px; }
	.search-controls { display: flex; gap: 8px; }
	input { min-width: 0; flex: 1; padding: 8px; border: 1px solid var(--n-line); border-radius: 5px; background: var(--n-note); color: inherit; font: inherit; }
	button { color: inherit; font: inherit; cursor: pointer; }
	button:not(.quiet) { border: 1px solid var(--n-line); border-radius: 5px; background: var(--n-note); padding: 7px 9px; }
	button:disabled { cursor: default; opacity: .6; }
	button:focus-visible, input:focus-visible { outline: 2px solid var(--n-accent); outline-offset: 2px; }
	.hint, .message { color: var(--n-muted); font-size: 12px; }
	.hint { margin: 12px 0; }
	ul { list-style: none; padding: 0; margin: 0; }
	li { border-top: 1px solid var(--n-line); padding: 13px 0; }
	.result-text { min-width: 0; display: grid; gap: 3px; overflow-wrap: anywhere; }
	.result-text strong { font-size: 14px; }
	.result-text span { color: var(--n-muted); font-size: 12px; }
	.result-actions, .paging { display: flex; gap: 8px; align-items: center; margin-top: 10px; }
	.result-actions button { min-width: 80px; }
	.failure { margin: 7px 0 0; color: var(--n-muted); }
	.paging { justify-content: space-between; border-top: 1px solid var(--n-line); padding-top: 12px; }
	@media (hover: none), (pointer: coarse) { button, input { min-height: 44px; } button { min-width: 44px; } }
</style>
