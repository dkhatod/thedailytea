<script lang="ts">
	import type { KeptMaterial } from '../api/notes';
	import type { SourceIdentity } from '../api/itemVersions';
	import NotebookSource from './NotebookSource.svelte';

	let { noteKey, kept, loading = false, problem = null, onRetry, onClose, onReleaseMark, onReleaseSource, onChanged }: {
		noteKey: string | null;
		kept: KeptMaterial | null;
		loading?: boolean;
		problem?: string | null;
		onRetry?: () => void;
		onClose: () => void;
		onReleaseMark?: (id: string) => void;
		onReleaseSource?: (id: string) => void;
		onChanged?: () => void;
	} = $props();
	let tab = $state<'comments' | 'sources'>('comments');
	let tabs = $state<HTMLDivElement>();
	let reading = $state<{ key: string; identity: SourceIdentity } | null>(null);
	const opened = $derived(reading?.key === noteKey ? reading?.identity : null);
	const versions = $derived([...new Map((kept?.marks ?? []).map((mark) => [mark.itemVersionId, mark])).values()]);

	function read(identity: SourceIdentity) {
		if (noteKey) { reading = { key: noteKey, identity }; tab = 'sources'; }
	}
	function navigateTabs(event: KeyboardEvent) {
		if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
		event.preventDefault();
		tab = event.key === 'Home' ? 'comments' : event.key === 'End' ? 'sources' : tab === 'comments' ? 'sources' : 'comments';
		reading = null;
		tabs?.querySelector<HTMLButtonElement>(`#margin-${tab}`)?.focus();
	}
</script>

<div class="margin-tabs" role="tablist" aria-label="Margin sections" bind:this={tabs}>
	{#each ['comments', 'sources'] as name (name)}
		<button id="margin-{name}" role="tab" aria-selected={tab === name} aria-controls="notebook-{name}" tabindex={tab === name ? 0 : -1} onclick={() => { tab = name as typeof tab; reading = null; }} onkeydown={navigateTabs}>{name === 'comments' ? 'Comments' : 'Sources'}</button>
	{/each}
	<button class="icon-button margin-close" aria-label="Close reference margin" onclick={onClose}>×</button>
</div>
<div class={['margin-body', { 'reading-source': Boolean(opened) }]} id="notebook-{tab}" role="tabpanel" aria-labelledby="margin-{tab}" tabindex="0">
	{#if opened}
		<NotebookSource identity={opened} onClose={() => reading = null} onDeleted={onChanged} />
	{:else if loading}
		<p class="empty-copy" role="status">Loading kept reading…</p>
	{:else if problem}
		<div role="status"><p class="empty-copy">{problem}</p>{#if onRetry}<button class="quiet" onclick={onRetry}>Retry kept reading</button>{/if}</div>
	{:else if tab === 'sources'}
		{#if kept?.sources.length}
			<section aria-label="Attached articles">
				<p class="link-heading">Attached articles</p>
				{#each kept.sources as source (source.itemId)}
					<div class="source-row">
						<button class="source-link" aria-label="Read latest saved version of {source.itemTitle ?? 'A story'}" onclick={() => read({ kind: 'item', id: source.itemId, title: source.itemTitle ?? 'A story' })}>{source.itemTitle ?? 'A story'}</button>
						<p class="source-version">Latest saved version</p>
						{#if onReleaseSource}<button class="quiet" onclick={() => onReleaseSource?.(source.itemId)}>Let go</button>{/if}
					</div>
				{/each}
			</section>
		{/if}
		{#if versions.length}
			<section aria-label="Kept passage versions">
				<p class="link-heading">Kept passage versions</p>
				{#each versions as mark (mark.itemVersionId)}
					<div class="source-row">
						<button class="source-link" aria-label="Read marked version of {mark.itemTitle ?? 'A story'}" onclick={() => read({ kind: 'version', id: mark.itemVersionId, title: mark.itemTitle ?? 'A story', blockIndex: mark.blockIndex })}>{mark.itemTitle ?? 'A story'}</button>
						<p class="source-version">Marked version</p>
					</div>
				{/each}
			</section>
		{/if}
		{#if !kept?.sources.length && !versions.length}<p class="empty-copy">No sources attached. Keep a passage or article from the reading to bring it here.</p>{/if}
	{:else if kept && (kept.marks.length > 0 || kept.sources.length > 0)}
		<section class="kept-material" aria-label="Kept from the reading">
			{#each kept.marks as mark (mark.highlightId)}
				<article class="capture">
					<p class="capture-origin">{mark.itemTitle ?? 'A story'}</p>
					<blockquote class="capture-quote"><button class="passage-link" aria-label="Read passage from {mark.itemTitle ?? 'A story'}" onclick={() => read({ kind: 'version', id: mark.itemVersionId, title: mark.itemTitle ?? 'A story', blockIndex: mark.blockIndex })}>{mark.quote}</button></blockquote>
					{#if onReleaseMark}<button class="quiet" onclick={() => onReleaseMark?.(mark.highlightId)}>Let go</button>{/if}
				</article>
			{/each}
			{#if kept.sources.length}
				<div class="links-pane"><p class="link-heading">Reading from</p>
					{#each kept.sources as source (source.itemId)}
						<div class="kept-other"><button onclick={() => read({ kind: 'item', id: source.itemId, title: source.itemTitle ?? 'A story' })}>{source.itemTitle ?? 'A story'}</button>{#if onReleaseSource}<button onclick={() => onReleaseSource?.(source.itemId)}>Let go</button>{/if}</div>
					{/each}
				</div>
			{/if}
		</section>
	{:else}
		<p class="empty-copy">Nothing kept yet. Keep a passage from the reading and it waits here.</p>
	{/if}
</div>

<style>
	.margin-close { margin-left: auto; }
	.margin-body.reading-source { padding: 0; overflow: hidden; }
	.passage-link, .source-link { padding: 0; border: 0; background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; }
	.passage-link:hover, .source-link:hover { text-decoration: underline; text-underline-offset: 3px; }
	.source-row { margin-bottom: 18px; }
	.source-link { font: 600 17px/1.4 'Source Serif 4', Georgia, serif; }
	.source-version { margin: 4px 0; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; }
</style>
