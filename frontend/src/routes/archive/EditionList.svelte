<script lang="ts">
	import { readerPath } from '../../lib/paper/routes';
	import { dayLabel } from './grouping';
	import WeatherGlyph from './WeatherGlyph.svelte';
	import type { DailyWeather } from '../../lib/weather/provider';
	import type { TemperatureUnit } from '../../lib/weather/weather';
	import type { ArchiveEdition, ArchivePaper } from './types';
	let { editions, papers, unread, query, total, hasMore, more, loading, weather, unit, loadedOnly }: {
		editions: ArchiveEdition[]; papers: ArchivePaper[]; unread: (edition: ArchiveEdition) => boolean | null; weather: Record<string, DailyWeather>; unit: TemperatureUnit;
		query: string; total: number; hasMore: boolean; more: () => void; loading: boolean; loadedOnly: boolean;
	} = $props();
	function paper(id: string) { return papers.find((item) => item.id === id); }
</script>
<section class="list" aria-label="Archived editions">
	{#if query}<h2>Search results · {total} {total === 1 ? 'edition' : 'editions'}{loadedOnly ? ' loaded' : ''}</h2>{/if}
	{#if !editions.length && !loading}<p class="none">{query ? 'No editions match your search.' : 'No loaded editions match this filter.'}</p>{/if}
	{#each editions as edition, i (edition.id)}
		{@const p = paper(edition.paper_id)}
		{#if i === 0 || editions[i - 1].archive_date !== edition.archive_date}<h3>{dayLabel(edition.archive_date)} <WeatherGlyph weather={weather[edition.archive_date]} {unit} /></h3>{/if}
		{#if p}<a class="row" href={readerPath(p.id, edition.number)}>
			<span class="swatch" style:background={p.accent} aria-hidden="true"></span>
			<span class="body"><strong>{p.name}</strong>{#if edition.headline}<span class="headline">{edition.headline}</span>{/if}<span class="meta">No. {edition.number}{edition.source ? ` · ${edition.source}` : ''}{edition.reading_minutes ? ` · ${edition.reading_minutes} min read` : ''}</span></span>
			<span class="badge">{unread(edition) === null ? 'Status unavailable' : unread(edition) ? 'Unread' : `${edition.item_count} ${edition.item_count === 1 ? 'story' : 'stories'}`}</span>
		</a>{/if}
	{/each}
	{#if loading}<p role="status">Loading editions…</p>{/if}
	{#if hasMore && !loading}<button class="more" type="button" onclick={more}>Show older editions</button>{/if}
</section>
<style>
	.list { margin-top: 26px; }
	h2, h3 { font: 600 17px 'Playfair Display', Georgia, serif; margin: 24px 0 10px; }
	.row { display: grid; grid-template-columns: 16px minmax(0,1fr) auto; gap: 16px; align-items: center; color: var(--paper-ink); background: var(--paper-sheet); border: 1px solid var(--paper-rule); padding: 16px; margin-bottom: 8px; text-decoration: none; transition: transform 120ms ease; }
	@media (hover: hover) and (pointer: fine) { .row:hover { transform: translateX(3px); } }
	.swatch { width: 12px; height: 42px; border-radius: 2px; }
	.body { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
	strong { font: 600 20px 'Playfair Display', Georgia, serif; overflow-wrap: anywhere; }
	.headline { font: 16px 'Source Serif 4', Georgia, serif; }
	.meta, .badge { font: 12px system-ui, sans-serif; }
	.badge { border: 1px solid var(--paper-rule); padding: 5px 8px; border-radius: 99px; white-space: nowrap; }
	.more { display: block; margin: 24px auto; padding: 10px 16px; border: 1px solid var(--paper-rule); background: var(--paper-sheet); color: var(--paper-ink); border-radius: 6px; cursor: pointer; }
	.none { padding: 24px; background: var(--paper-sheet); color: var(--paper-ink); }
	@media (max-width: 600px) { .row { gap: 8px; padding: 12px 8px; } .badge { font-size: 10px; } }
	@media (prefers-reduced-motion: reduce) { .row { transition: none; } .row:hover { transform: none; } }
</style>
