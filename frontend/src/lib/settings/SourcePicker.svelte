<script lang="ts">
	import { onMount } from 'svelte';
	import Autocomplete from './Autocomplete.svelte';
	import type { SourceChoice } from './data';
	import { selectedSources } from './selection';

	interface Props {
		slug: string;
		sectionKey: string;
		index: number;
		aliases: string[];
		tags: string[];
		initial: SourceChoice[];
		resolved: SourceChoice[];
		initialCursor: string | null;
		initialQuery: string;
		onchange: (alias: string, checked: boolean) => void;
	}
	let { slug, sectionKey, index, aliases, tags, initial, resolved, initialCursor, initialQuery, onchange }: Props = $props();
	let enhanced = $state(false);
	onMount(() => { enhanced = true; });
	const selected = $derived(selectedSources(aliases, [...initial, ...resolved]));
	const available = $derived(initial.filter((item) => !aliases.includes(item.alias)));
	function matchingTags(source: SourceChoice) {
		return source.tags.filter((channel) => tags.some((tag) => tag.trim().toLowerCase() === channel.trim().toLowerCase()));
	}
	const reached = $derived(available.filter((source) => matchingTags(source).length));
	const other = $derived(available.filter((source) => !matchingTags(source).length));
	const searchForm = $derived(`source-search-${index}`);
	const nextUrl = $derived(`?source_q=${encodeURIComponent(initialQuery)}&source_cursor=${encodeURIComponent(initialCursor ?? '')}&section=${encodeURIComponent(sectionKey)}`);
</script>

{#if enhanced}
	<Autocomplete id="source-query-{index}" label="Search sources for section {index + 1}" kind="source" {slug} selected={aliases} known={[...initial, ...resolved]} {tags} section={index + 1} {onchange} />
	{#each aliases as alias (alias)}<input type="hidden" name="sections.{index}.sources" value={alias} />{/each}
{:else}
	<div class="picker">
		{#if selected.length}
			<p class="caption">Pinned to this section</p>
			<div class="list" aria-label="Pinned sources">
				{#each selected as source (source.alias)}
					<label class="row"><input type="checkbox" name="sections.{index}.sources" value={source.alias} checked /><span><strong>{source.name}</strong>{#if source.missing}<small>Name unavailable · {source.alias}</small>{/if}</span></label>
				{/each}
			</div>
		{/if}
		<label class="caption" for="source-query-{index}">Find a source</label>
		<div class="search-line">
			<input id="source-query-{index}" aria-label="Search sources for section {index + 1}" form={searchForm} type="search" name="source_q" maxlength="100" placeholder="Search by name or tag" value={initialQuery} autocomplete="off" />
			<button type="submit" form={searchForm}>Search</button>
		</div>
		<p class="note">Searching reloads this page. Save any changes first.</p>
		{#snippet sourceRows(list: SourceChoice[])}
			{#each list as source (source.id)}
				<label class="row"><input type="checkbox" name="sections.{index}.sources" value={source.alias} /><span><strong>{source.name}</strong>{#if matchingTags(source).length}<small>Included by {matchingTags(source).map((tag) => `#${tag}`).join('  ')}</small>{/if}</span></label>
			{/each}
		{/snippet}
		{#if tags.length}
			{#if reached.length}<div class="list"><p class="caption">Reached by your tags</p>{@render sourceRows(reached)}</div>{/if}
			{#if other.length}<div class="list"><p class="caption">Other results</p>{@render sourceRows(other)}</div>{/if}
		{:else}
			<div class="list" aria-label="Source search results">{@render sourceRows(available)}</div>
		{/if}
		{#if !available.length}<p class="note">No more sources match this search.</p>{/if}
		{#if initialCursor}<a class="more" href={nextUrl}>Show more sources ↓</a>{/if}
	</div>
{/if}

<style>
	.picker { display: grid; gap: .55rem; padding: .75rem 0 .25rem; }
	.caption { margin: 0; font: 600 .73rem/1.3 var(--font-sans, sans-serif); letter-spacing: .035em; color: var(--pp-ink-2); }
	.search-line { display: flex; gap: .4rem; }
	.search-line input { width: 100%; min-width: 0; padding: .65rem .75rem; border: 1px solid var(--pp-edge-2); border-radius: .4rem; color: var(--pp-ink); background: var(--pp-paper); font: inherit; }
	.list { display: grid; gap: .15rem; }
	.row { display: flex; align-items: center; gap: .7rem; min-height: 2.75rem; padding: .4rem .55rem; border-radius: .35rem; cursor: pointer; }
	.row:hover { background: color-mix(in srgb, var(--pp-ink) 5%, transparent); }
	.row input { accent-color: var(--pp-coffee); width: 1rem; height: 1rem; flex: none; }
	.row strong { display: block; font-weight: 550; }
	.row small { display: block; margin-top: .1rem; color: var(--pp-ink-3); font-size: .75rem; }
	.note { margin: 0; color: var(--pp-ink-3); font-size: .78rem; }
	.more, .search-line button { justify-self: start; border: 0; padding: .4rem 0; color: var(--pp-coffee); background: none; font-family: inherit; font-size: .82rem; font-weight: 600; line-height: 1.3; text-decoration: underline; text-underline-offset: .2em; cursor: pointer; }
	input:focus-visible, button:focus-visible, a:focus-visible { outline: 2px solid var(--pp-coffee); outline-offset: 3px; }
</style>
