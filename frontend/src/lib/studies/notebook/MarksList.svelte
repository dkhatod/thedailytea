<script lang="ts">
	import CaptureCard from './CaptureCard.svelte';
	import type { StudyMark } from './fixtures';

	/**
	 * Comments from attached sources, grouped by article. Bare highlights remain
	 * in the source reader; pinning a comment moves it out of its source group.
	 */
	let {
		sources,
		marks,
		kept,
		setAside,
		pending = [],
		onOpenArticle,
		onInspect,
		onKeep,
		onSetAside,
		onFind
	}: {
		sources: { id: string; title: string; publication: string }[];
		marks: StudyMark[];
		kept: string[];
		setAside: string[];
		pending?: string[];
		onOpenArticle: (sourceId: string, blockIndex?: number) => void;
		onInspect: (mark: StudyMark) => void;
		onKeep: (id: string) => void;
		onSetAside?: (id: string) => void;
		/** Finds the other notes that pinned this mark. */
		onFind?: (id: string) => void;
	} = $props();

	let collapsed = $state<Record<string, boolean>>({});
	let asideOpen = $state<Record<string, boolean>>({});
	let sourceFilter = $state('');

	// When a sink empties, its disclosure forgets it was open: the next parked
	// card appears in a collapsed disclosure, not one that was left expanded.
	$effect(() => {
		for (const source of sources) {
			const parked = scoped.some((mark) => mark.sourceId === source.id && setAside.includes(mark.id));
			if (!parked && asideOpen[source.id]) asideOpen[source.id] = false;
		}
	});

	const visible = $derived(
		sources.filter((source) => `${source.title} ${source.publication}`.toLocaleLowerCase().includes(sourceFilter.toLocaleLowerCase()))
	);
	const scoped = $derived(marks.filter((mark) => !!mark.note && sources.some((source) => source.id === mark.sourceId)));
	function group(sourceId: string) {
		return scoped.filter((mark) => mark.sourceId === sourceId);
	}
</script>

<div class="marks-list">
	{#if sources.length > 1}
		<label class="find-source"><span class="sr-only">Find attached sources</span><input type="search" bind:value={sourceFilter} placeholder="Find a source…" autocomplete="off" /></label>
	{/if}
	{#each visible as source (source.id)}
		{@const marks_ = group(source.id)}
		{@const open = collapsed[source.id] !== true}
		<section class="capture-group" aria-label="Comments from {source.title}">
			<div class="capture-source">
				<button class="group-toggle" aria-expanded={open} aria-label={open ? 'Hide comments from ' + source.title : 'Show comments from ' + source.title} onclick={() => (collapsed[source.id] = open)}>
					<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4 2l4 4-4 4" /></svg>
				</button>
				<div>
					<button class="source-title" title="Read this article beside your writing" onclick={() => onOpenArticle(source.id)}>{source.title}</button>
				</div>
			</div>
			{#if open}
				{#if sources.length > 1}<p class="group-count">{marks_.length} {marks_.length === 1 ? 'comment' : 'comments'}</p>{/if}
				{#each marks_.filter((mark) => !setAside.includes(mark.id) && !kept.includes(mark.id)) as mark (mark.id)}
					<CaptureCard {mark} sourceTitle={source.title} kept={kept.includes(mark.id)} busy={pending.includes(mark.id)} onKeep={() => onKeep(mark.id)} onSetAside={onSetAside ? () => onSetAside?.(mark.id) : undefined} onFind={onFind ? () => onFind(mark.id) : undefined} onInspect={() => onInspect(mark)} />
				{:else}
					<p class="empty-copy">{marks_.some((mark) => kept.includes(mark.id)) ? 'Pinned above.' : marks_.some((mark) => setAside.includes(mark.id)) ? 'Comments are set aside below.' : 'No comments in this source yet.'}</p>
				{/each}
				{#if marks_.some((mark) => setAside.includes(mark.id))}
					{@const parked = marks_.filter((mark) => setAside.includes(mark.id))}
					<button class="aside-toggle" aria-expanded={asideOpen[source.id] === true} onclick={() => (asideOpen[source.id] = asideOpen[source.id] !== true)}>
						Set aside · {parked.length}
					</button>
					{#if asideOpen[source.id]}
						<div class="aside-marks">
							{#each parked as mark (mark.id)}
								<CaptureCard {mark} sourceTitle={source.title} kept={kept.includes(mark.id)} setAside busy={pending.includes(mark.id)} onKeep={() => onKeep(mark.id)} onSetAside={onSetAside ? () => onSetAside?.(mark.id) : undefined} onFind={onFind ? () => onFind(mark.id) : undefined} onInspect={() => onInspect(mark)} />
							{/each}
						</div>
					{/if}
				{/if}
			{/if}
		</section>
	{:else}
		<p class="empty-copy">No attached source matches that name.</p>
	{/each}
</div>

<style>
	.marks-list { display: grid; gap: 4px; }
	.find-source input { width: 100%; box-sizing: border-box; min-height: 33px; padding: 6px 9px; border: 1px solid var(--n-line); border-radius: 7px; background: var(--n-note); color: var(--n-fg); font: 11px system-ui, sans-serif; }
	.capture-group + .capture-group { margin-top: 24px; padding-top: 20px; border-top: 1px solid var(--n-line); }
	.capture-source { display: flex; gap: 7px; align-items: flex-start; padding-bottom: 6px; }
	.group-toggle { display: grid; place-items: center; width: 20px; height: 20px; margin-top: 2px; padding: 0; border: 0; background: transparent; color: var(--n-muted); cursor: pointer; }
	.group-toggle svg { width: 11px; height: 11px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; transition: transform 140ms ease; }
	.group-toggle[aria-expanded='true'] svg { transform: rotate(90deg); }
	.source-title { padding: 0; border: 0; background: transparent; color: var(--n-fg); font: 600 19px/1.25 'Source Serif 4', Georgia, serif; text-align: left; cursor: pointer; }
	.source-title:hover { text-decoration: underline; text-decoration-color: #c6b797; text-underline-offset: 4px; }
	.group-count { margin: 0 0 12px 27px; color: var(--n-muted); font: 11px/1.5 system-ui, sans-serif; }
	.aside-toggle { margin-top: 6px; padding: 4px 0; border: 0; background: transparent; color: var(--n-muted); font: 11px/1.6 system-ui, sans-serif; text-decoration: underline; text-decoration-color: var(--n-line); cursor: pointer; }
	.aside-marks { margin-top: 8px; opacity: 0.62; }
	.sr-only { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
	@media (hover: none), (pointer: coarse) {
		.group-toggle { flex-shrink: 0; width: 44px; height: 44px; margin-top: 0; }
		.find-source input { min-height: 44px; }
		.aside-toggle { min-height: 44px; margin-top: 0; display: flex; align-items: center; }
	}
</style>
