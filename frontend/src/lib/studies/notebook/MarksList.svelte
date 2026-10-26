<script lang="ts">
	import CaptureCard from './CaptureCard.svelte';
	import type { StudyMark } from './fixtures';

	/**
	 * Every mark from the attached sources, grouped by article. A mark is one
	 * annotation with an optional comment, so the totals here are a total and a
	 * subset, never two numbers to add.
	 */
	let {
		sources,
		marks,
		kept,
		setAside,
		filter = 'all',
		onFilter,
		onOpenArticle,
		onInspect,
		onKeep,
		onSetAside
	}: {
		sources: { id: string; title: string; publication: string }[];
		marks: StudyMark[];
		kept: string[];
		setAside: string[];
		filter?: 'all' | 'commented' | 'plain';
		onFilter: (filter: 'all' | 'commented' | 'plain') => void;
		onOpenArticle: (sourceId: string, blockIndex?: number) => void;
		onInspect: (mark: StudyMark) => void;
		onKeep: (id: string) => void;
		onSetAside: (id: string) => void;
	} = $props();

	let collapsed = $state<Record<string, boolean>>({});
	let asideOpen = $state<Record<string, boolean>>({});
	let sourceFilter = $state('');

	const visible = $derived(
		sources.filter((source) => `${source.title} ${source.publication}`.toLocaleLowerCase().includes(sourceFilter.toLocaleLowerCase()))
	);
	/** Only marks from this note's own sources: an unattached article is not a count. */
	const scoped = $derived(marks.filter((mark) => sources.some((source) => source.id === mark.sourceId)));
	// Counts are a set and a subset: a comment is an attribute of a mark. Never add them.
	const counts = $derived({ total: scoped.length, commented: scoped.filter((mark) => !!mark.note).length });
	const matches = (mark: StudyMark) => (filter === 'commented' ? !!mark.note : filter === 'plain' ? !mark.note : true);
	function group(sourceId: string) {
		return scoped.filter((mark) => mark.sourceId === sourceId && matches(mark));
	}
</script>

<div class="marks-list">
	{#if sources.length > 1}
		<label class="find-source"><span class="sr-only">Find attached sources</span><input type="search" bind:value={sourceFilter} placeholder="Find a source…" autocomplete="off" /></label>
	{/if}
	<div class="marks-head">
		<p class="marks-count" role="status">
			<strong>{counts.total}</strong> {counts.total === 1 ? 'mark' : 'marks'}{#if counts.commented}<span>{' · '}{counts.commented} with {counts.commented === 1 ? 'a comment' : 'comments'}</span>{/if}
		</p>
		<label class="marks-filter"><span class="sr-only">Show</span>
			<select value={filter} onchange={(event) => onFilter(event.currentTarget.value as typeof filter)}>
				<option value="all">All marks</option>
				<option value="commented">With comments</option>
				<option value="plain">Without comments</option>
			</select>
		</label>
	</div>

	{#each visible as source (source.id)}
		{@const marks_ = group(source.id)}
		{@const open = collapsed[source.id] !== true}
		{@const local = { total: marks_.length, commented: marks_.filter((mark) => !!mark.note).length }}
		<section class="capture-group" aria-label="Marks from {source.title}">
			<div class="capture-source">
				<button class="group-toggle" aria-expanded={open} aria-label={open ? 'Hide marks from ' + source.title : 'Show marks from ' + source.title} onclick={() => (collapsed[source.id] = open)}>
					<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M4 2l4 4-4 4" /></svg>
				</button>
				<div>
					<button class="source-title" title="Read this article beside your writing" onclick={() => onOpenArticle(source.id)}>{source.title}</button>
				</div>
			</div>
			{#if open}
				{#if sources.length > 1}<p class="group-count">{local.total} {local.total === 1 ? 'mark' : 'marks'}{#if local.commented} · {local.commented} with comments{/if}</p>{/if}
				{#each marks_.filter((mark) => !setAside.includes(mark.id)) as mark (mark.id)}
					<CaptureCard {mark} kept={kept.includes(mark.id)} showComment={filter !== 'plain'} onKeep={() => onKeep(mark.id)} onSetAside={() => onSetAside(mark.id)} onInspect={() => onInspect(mark)} />
				{:else}
					<p class="empty-copy">No {filter === 'commented' ? 'comments' : filter === 'plain' ? 'uncommented marks' : 'marks'} in this source yet.</p>
				{/each}
				{#if marks_.some((mark) => setAside.includes(mark.id))}
					{@const parked = marks_.filter((mark) => setAside.includes(mark.id))}
					<button class="aside-toggle" aria-expanded={asideOpen[source.id] === true} onclick={() => (asideOpen[source.id] = asideOpen[source.id] !== true)}>
						Set aside · {parked.length}
					</button>
					{#if asideOpen[source.id]}
						<div class="aside-marks">
							{#each parked as mark (mark.id)}
								<CaptureCard {mark} kept={kept.includes(mark.id)} setAside showComment={filter !== 'plain'} onKeep={() => onKeep(mark.id)} onSetAside={() => onSetAside(mark.id)} onInspect={() => onInspect(mark)} />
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
	.marks-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin: 10px 0 16px; }
	.marks-count { margin: 0; color: var(--n-muted); font: 11px/1.5 system-ui, sans-serif; }
	.marks-count strong { color: var(--n-fg); }
	.marks-filter select { padding: 4px 6px; border: 1px solid var(--n-line); border-radius: 6px; background: var(--n-note); color: var(--n-fg); font: 11px system-ui, sans-serif; }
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
</style>
