<script lang="ts">
	import { tick } from 'svelte';
	import { readerPath } from '../../lib/paper/routes';
	import { dayLabel } from './grouping';
	import WeatherGlyph from './WeatherGlyph.svelte';
	import type { DailyWeather } from '../../lib/weather/provider';
	import type { TemperatureUnit } from '../../lib/weather/weather';
	import type { ArchiveEdition, ArchivePaper } from './types';
	let { day, editions, papers, unread, close, markAll, weather, unit }: {
		day: string; editions: ArchiveEdition[]; papers: ArchivePaper[]; weather: DailyWeather | undefined; unit: TemperatureUnit;
		unread: (edition: ArchiveEdition) => boolean | null;
		close: () => void; markAll: (editions: ArchiveEdition[]) => void;
	} = $props();
	let closeButton: HTMLButtonElement;
	let dialog: HTMLDialogElement;
	$effect(() => { day; if (!dialog.open) dialog.showModal(); void tick().then(() => closeButton?.focus()); });
	function paper(id: string) { return papers.find((item) => item.id === id); }
</script>

<dialog bind:this={dialog} class="drawer" aria-labelledby="drawer-date" oncancel={(event) => { event.preventDefault(); close(); }}>
	<div class="top"><div><span>Back issues</span><h2 id="drawer-date">{dayLabel(day)}</h2><WeatherGlyph {weather} {unit} /></div><button bind:this={closeButton} type="button" onclick={close}>Close ✕</button></div>
	{#each editions as edition (edition.id)}
		{@const p = paper(edition.paper_id)}
		{#if p}
			<a class="edition" href={readerPath(p.id, edition.number)}>
				<span class="badge">{unread(edition) === null ? 'Status unavailable' : unread(edition) ? 'Unread' : 'Read'}</span>
				<span class="meta">No. {edition.number} · {edition.item_count} {edition.item_count === 1 ? 'story' : 'stories'}</span>
				<strong>{p.name}</strong>
				{#if edition.headline}<span class="headline">{edition.headline}</span>{/if}
				{#if edition.source || edition.reading_minutes}<span class="meta">{edition.source ?? ''}{edition.source && edition.reading_minutes ? ' · ' : ''}{edition.reading_minutes ? `${edition.reading_minutes} min read` : ''}</span>{/if}
			</a>
		{/if}
	{/each}
	{#if editions.some((edition) => unread(edition) === true)}<button class="mark" type="button" onclick={() => markAll(editions)}>Mark all as read</button>{/if}
</dialog>

<style>
	.drawer { position: fixed; inset: 0 0 0 auto; margin: 0; max-width: 100%; max-height: 100dvh; height: 100dvh; width: min(440px, 100%); box-sizing: border-box; overflow-y: auto; padding: 26px; background: var(--paper-sheet); color: var(--paper-ink); border: 0; border-left: 1px solid var(--paper-rule); box-shadow: -10px 0 32px color-mix(in srgb, var(--paper-ink) 20%, transparent); transition: transform 240ms cubic-bezier(.32,.72,0,1), opacity 240ms cubic-bezier(.32,.72,0,1); }
	.drawer::backdrop { background: color-mix(in srgb, var(--paper-ink) 20%, transparent); }
	@starting-style { .drawer { transform: translateX(100%); opacity: 0; } }
	.top { display: flex; justify-content: space-between; gap: 16px; align-items: start; border-bottom: 1px solid var(--paper-rule); padding-bottom: 20px; }
	.top span, .meta, .badge { font: 12px system-ui, sans-serif; }
	h2 { font: 600 25px 'Playfair Display', Georgia, serif; margin: 6px 0 0; }
	button { color: inherit; cursor: pointer; border: 1px solid var(--paper-rule); border-radius: 6px; padding: 9px 12px; background: var(--paper-sheet); }
	.edition { color: inherit; text-decoration: none; display: flex; flex-direction: column; gap: 8px; padding: 20px 0; border-bottom: 1px solid var(--paper-rule); }
	.edition strong { font: 600 22px 'Playfair Display', Georgia, serif; }
	.headline { font: 18px 'Source Serif 4', Georgia, serif; }
	.badge { align-self: flex-start; padding: 4px 8px; border: 1px solid var(--paper-rule); border-radius: 99px; }
	.mark { margin-top: 20px; }
	@media (max-width: 600px) { .drawer { inset: auto 0 0; height: auto; width: 100%; max-height: 80dvh; border-left: 0; border-top: 1px solid var(--paper-rule); border-radius: 16px 16px 0 0; } @starting-style { .drawer { transform: translateY(100%); } } }
	@media (prefers-reduced-motion: reduce) { .drawer { transition: opacity 120ms; } @starting-style { .drawer { transform: none; } } }
</style>
